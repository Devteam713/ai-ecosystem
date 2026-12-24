"""Vendor scorecard: weighted score over the metrics actually supplied.

Default weights: on_time 40, quality 40, fill_rate 20. A metric whose
inputs are missing is unavailable and the remaining weights are
renormalized (stated per vendor) - a missing metric is never scored 0
or 100 by assumption. Price is reported, not scored, unless a
benchmark_price column is supplied (price_score = benchmark/price*100,
capped at 100, weight 0 by default so it never silently changes rank).
"""
from __future__ import annotations

from .ingest import map_rows, parse_number, r2

ALIASES = {
    "vendor": ["vendor", "supplier", "vendor_name", "supplier_name", "name"],
    "orders": ["orders", "order_count", "total_orders", "po_count"],
    "on_time_orders": ["on_time_orders", "orders_on_time", "on_time_count"],
    "on_time_pct": ["on_time_pct", "on_time_percent", "otd_pct",
                    "on_time_delivery_pct"],
    "units_received": ["units_received", "total_units", "units", "received"],
    "defective_units": ["defective_units", "defects", "rejects",
                        "defective", "units_defective"],
    "defect_rate_pct": ["defect_rate_pct", "defect_pct", "reject_rate_pct"],
    "fill_rate_pct": ["fill_rate_pct", "fill_pct", "fill_rate"],
    "avg_lead_time_days": ["avg_lead_time_days", "lead_time_days",
                           "average_lead_time_days"],
    "unit_price": ["unit_price", "price", "avg_unit_price"],
    "benchmark_price": ["benchmark_price", "market_price", "target_price"],
    "spend": ["spend", "total_spend", "annual_spend"],
}

DEFAULT_WEIGHTS = {"on_time": 40.0, "quality": 40.0, "fill_rate": 20.0}


def _pct(value):
    """Accept 0-1 fractions and 0-100 percents; return percent."""
    if value is None:
        return None
    return value * 100.0 if 0 < value <= 1 else value


def _vendor(row: dict, weights: dict) -> dict:
    n = {k: parse_number(row.get(k)) for k in ALIASES if k != "vendor"}
    reasons = {}

    on_time = _pct(n["on_time_pct"])
    if on_time is None and n["orders"] and n["on_time_orders"] is not None:
        on_time = n["on_time_orders"] / n["orders"] * 100.0
    if on_time is None:
        reasons["on_time_pct"] = ("needs on_time_pct, or orders + "
                                  "on_time_orders")
    defect = _pct(n["defect_rate_pct"])
    if defect is None and n["units_received"] and \
            n["defective_units"] is not None:
        defect = n["defective_units"] / n["units_received"] * 100.0
    quality = 100.0 - defect if defect is not None else None
    if quality is None:
        reasons["quality_pct"] = ("needs defect_rate_pct, or units_received "
                                  "+ defective_units")
    fill = _pct(n["fill_rate_pct"])
    if fill is None:
        reasons["fill_rate_pct"] = "needs fill_rate_pct"
    price_score = None
    if n["unit_price"] and n["benchmark_price"]:
        price_score = min(100.0, n["benchmark_price"] / n["unit_price"] * 100)
    else:
        reasons["price_score"] = ("needs unit_price + benchmark_price; "
                                  "price alone is reported, not scored")

    metrics = {"on_time": on_time, "quality": quality, "fill_rate": fill}
    used = {k: weights[k] for k, v in metrics.items()
            if v is not None and weights.get(k, 0) > 0}
    score = None
    if used:
        score = sum(metrics[k] * w for k, w in used.items()) / sum(used.values())
    else:
        reasons["score"] = "no scored metric (on_time/quality/fill) supplied"

    return {
        "vendor": row.get("vendor"),
        "orders": r2(n["orders"]), "on_time_pct": r2(on_time),
        "defect_rate_pct": r2(defect), "quality_pct": r2(quality),
        "fill_rate_pct": r2(fill),
        "avg_lead_time_days": r2(n["avg_lead_time_days"]),
        "unit_price": r2(n["unit_price"]), "price_score": r2(price_score),
        "spend": r2(n["spend"]),
        "score": r2(score),
        "weights_used": used,
        "weights_renormalized": bool(used) and len(used) < len(weights),
        "unavailable": reasons,
    }


def vendor_scorecard(ds, weights: dict | None = None) -> dict:
    weights = {**DEFAULT_WEIGHTS, **(weights or {})}
    rows, coverage = map_rows(ds, ALIASES)
    vendors = [_vendor(r, weights) for r in rows]
    ranked = sorted([v for v in vendors if v["score"] is not None],
                    key=lambda v: -v["score"])
    for i, v in enumerate(ranked, 1):
        v["rank"] = i
    for v in vendors:
        v.setdefault("rank", None)
    return {
        "coverage": coverage,
        "weights": weights,
        "vendors": vendors,
        "ranking": [{"rank": v["rank"], "vendor": v["vendor"],
                     "score": v["score"]} for v in ranked],
        "unranked": [v["vendor"] for v in vendors if v["score"] is None],
        "notes": ["Score = weighted mean of available metrics (0-100); "
                  "weights renormalize over available metrics and that is "
                  "flagged per vendor.",
                  "A score compares supplied history only; small order "
                  "counts make percentages noisy - orders are shown."],
    }
