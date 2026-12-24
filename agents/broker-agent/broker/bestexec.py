"""Best-execution analysis on supplied PAPER fills.

Per fill: slippage vs arrival price in bps, signed as cost
(positive = worse than arrival, negative = price improvement).
Aggregates are quantity-weighted where stated. Latency is reported
only when a latency_ms column is supplied -- otherwise unavailable.
Also accepts this tool's own `simulate` JSON output (orders list).
"""
from __future__ import annotations

import statistics

from .ingest import parse_number


def _fill_rows(ds):
    rows = []
    for row in ds.rows:
        # simulate-JSON shape: one row per order with avg_fill_price etc.
        side = str(row.get("side") or "").lower().strip()
        ordered = parse_number(row.get("quantity"))
        filled = parse_number(row.get("filled_qty"))
        arrival = parse_number(row.get("arrival_price"))
        fill_price = parse_number(row.get("fill_price"))
        rows.append({"side": side, "broker": row.get("broker"),
                     "symbol": row.get("symbol"),
                     "qty_ordered": ordered, "qty_filled": filled,
                     "arrival_price": arrival, "fill_price": fill_price,
                     "latency_ms": parse_number(row.get("latency_ms"))})
    return rows


def _stats(rows):
    usable = [r for r in rows if r["side"] in ("buy", "sell")
              and r["arrival_price"] and r["fill_price"] is not None
              and (r["qty_filled"] or 0) > 0]
    ordered = sum(r["qty_ordered"] for r in rows if r["qty_ordered"])
    filled = sum(r["qty_filled"] for r in rows if r["qty_filled"])
    out = {"fills_supplied": len(rows),
           "fills_with_slippage_data": len(usable),
           "qty_ordered": ordered or None, "qty_filled": filled or None,
           "fill_rate_pct": (round(filled / ordered * 100.0, 4)
                             if ordered else None)}
    if not usable:
        out["slippage"] = {"available": False,
                           "reason": "need side, arrival_price, fill_price "
                                     "and filled_qty > 0"}
    else:
        per = []
        for r in usable:
            diff = (r["fill_price"] - r["arrival_price"]) if r["side"] == "buy" \
                else (r["arrival_price"] - r["fill_price"])
            per.append({"bps": diff / r["arrival_price"] * 10000.0,
                        "cost": diff * r["qty_filled"], "qty": r["qty_filled"]})
        total_qty = sum(p["qty"] for p in per)
        bps = [p["bps"] for p in per]
        out["slippage"] = {
            "available": True,
            "qty_weighted_avg_bps": round(
                sum(p["bps"] * p["qty"] for p in per) / total_qty, 4),
            "mean_bps": round(statistics.fmean(bps), 4),
            "median_bps": round(statistics.median(bps), 4),
            "worst_bps": round(max(bps), 4), "best_bps": round(min(bps), 4),
            "pct_price_improved": round(
                sum(1 for b in bps if b < 0) / len(bps) * 100.0, 4),
            "total_slippage_cost": round(sum(p["cost"] for p in per), 4),
            "sign_convention": "positive bps/cost = worse than arrival; "
                               "negative = price improvement",
        }
    lat = sorted(r["latency_ms"] for r in rows if r["latency_ms"] is not None)
    if lat:
        # nearest-rank p95
        idx = max(0, -(-95 * len(lat) // 100) - 1)
        out["latency_ms"] = {"available": True, "n": len(lat),
                             "mean": round(statistics.fmean(lat), 4),
                             "median": round(statistics.median(lat), 4),
                             "p95": lat[idx], "max": lat[-1]}
    else:
        out["latency_ms"] = {"available": False,
                             "reason": "no latency_ms column supplied"}
    return out


def best_execution(ds) -> dict:
    rows = _fill_rows(ds)
    if not rows:
        raise ValueError("no fill rows in file")
    result = {"paper_only": True, "coverage": ds.coverage(),
              "overall": _stats(rows)}
    brokers = sorted({str(r["broker"]) for r in rows if r["broker"]})
    if brokers:
        result["by_broker"] = {b: _stats([r for r in rows
                                          if str(r["broker"]) == b])
                               for b in brokers}
    result["note"] = ("Paper fills only. Slippage vs arrival is one "
                      "best-execution input, not a complete assessment "
                      "(speed, likelihood of execution, size, and venue "
                      "are not in this data unless supplied).")
    return result
