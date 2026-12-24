"""Broker comparison scorecard from user-supplied terms.

Weighted, min-max normalized (0-100 per criterion) across the brokers
in the file. Lower is better for costs; higher is better for
platform/features. A missing field is unavailable for that broker:
its weight is renormalized over the criteria actually present, and
the gap is reported -- never filled with an invented value.
Scores compare only the supplied set; they are not a recommendation.
"""
from __future__ import annotations

from .ingest import parse_number

# criterion -> (field, lower_is_better, default_weight)
CRITERIA = {
    "commission": ("commission_per_trade", True, 0.25),
    "spread": ("spread_bps", True, 0.25),
    "account_fee": ("account_fee_monthly", True, 0.15),
    "margin_rate": ("margin_rate_pct", True, 0.15),
    "platform": ("platform_score", False, 0.20),
}
# features_count is an alternative source for the platform criterion
_PLATFORM_FALLBACK = "features_count"


def parse_weights(spec: str | None) -> dict:
    """'commission=0.4,spread=0.3,...' -> normalized weight dict."""
    weights = {k: v[2] for k, v in CRITERIA.items()}
    if spec:
        for part in spec.split(","):
            if "=" not in part:
                raise ValueError(f"bad weight {part!r}; use name=value")
            name, val = part.split("=", 1)
            name = name.strip().lower()
            if name not in CRITERIA:
                raise ValueError(f"unknown criterion {name!r}; "
                                 f"choose from {sorted(CRITERIA)}")
            try:
                w = float(val)
            except ValueError:
                raise ValueError(f"weight for {name} is not a number: {val!r}")
            if w < 0:
                raise ValueError(f"weight for {name} must be >= 0")
            weights[name] = w
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("weights must sum to more than 0")
    return {k: round(w / total, 6) for k, w in weights.items()}


def _value(row, criterion):
    field = CRITERIA[criterion][0]
    v = parse_number(row.get(field))
    if v is None and criterion == "platform":
        v = parse_number(row.get(_PLATFORM_FALLBACK))
        if v is not None:
            return v, _PLATFORM_FALLBACK
    return v, field


def scorecard(ds, weights_spec: str | None = None) -> dict:
    weights = parse_weights(weights_spec)
    brokers = []
    for i, row in enumerate(ds.rows):
        name = str(row.get("broker") or "").strip() or f"row_{i + 1}"
        vals = {c: _value(row, c) for c in CRITERIA}
        brokers.append({"broker": name, "values": vals})
    if not brokers:
        raise ValueError("no broker rows in file")

    # min/max per criterion over brokers that supplied it
    bounds = {}
    for c in CRITERIA:
        present = [b["values"][c][0] for b in brokers if b["values"][c][0] is not None]
        bounds[c] = (min(present), max(present)) if present else None

    ranked = []
    for b in brokers:
        detail, weighted, weight_used = {}, 0.0, 0.0
        for c, (_, lower_better, _) in CRITERIA.items():
            v, field = b["values"][c]
            if v is None or bounds[c] is None:
                detail[c] = {"value": None, "field": field, "score": None,
                             "available": False,
                             "reason": f"{field} not supplied for this broker"}
                continue
            lo, hi = bounds[c]
            if hi == lo:
                score = 100.0  # no differentiation in supplied set
            elif lower_better:
                score = (hi - v) / (hi - lo) * 100.0
            else:
                score = (v - lo) / (hi - lo) * 100.0
            detail[c] = {"value": v, "field": field, "score": round(score, 2),
                         "available": True}
            weighted += weights[c] * score
            weight_used += weights[c]
        total = round(weighted / weight_used, 2) if weight_used > 0 else None
        ranked.append({
            "broker": b["broker"], "total_score": total,
            "available": total is not None,
            "reason": None if total is not None else
                      "no scoreable fields supplied for this broker",
            "weight_coverage": round(weight_used, 4),
            "missing_criteria": [c for c, d in detail.items() if not d["available"]],
            "criteria": detail,
        })
    ranked.sort(key=lambda r: (r["total_score"] is None,
                               -(r["total_score"] or 0), r["broker"]))
    for i, r in enumerate(ranked, 1):
        r["rank"] = i if r["total_score"] is not None else None
    return {
        "paper_only": True,
        "coverage": ds.coverage(),
        "weights": weights,
        "method": "min-max normalization (0-100) across supplied brokers per "
                  "criterion; missing criteria excluded and remaining weights "
                  "renormalized (see weight_coverage). Comparison of the "
                  "supplied set only -- not a recommendation.",
        "criteria_bounds": {c: ({"min": b[0], "max": b[1]} if b else
                                {"available": False,
                                 "reason": "no broker supplied this field"})
                            for c, b in bounds.items()},
        "ranking": ranked,
    }
