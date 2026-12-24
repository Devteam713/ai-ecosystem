"""Funnel report.

Two honest sources, in priority order:
1. Explicit stage data (stage + count columns): stages in first-appearance
   order, counts summed per stage. Stages are never inferred or reordered
   to look monotonic; a later stage larger than an earlier one is flagged.
2. Campaign aggregates: impressions -> clicks -> conversions
   (-> new_customers when present). This is an aggregate funnel over summed
   totals, not person-level tracking -- the output says so.
With neither, the funnel is unavailable.
"""
from __future__ import annotations

from .ingest import Dataset
from .metrics import totals


def _stages(pairs: list[tuple[str, float]], basis: str) -> dict:
    stages = []
    for i, (name, count) in enumerate(pairs):
        entry = {"stage": name, "count": round(count, 2)}
        if i == 0:
            entry["conversion_from_previous_pct"] = None
            entry["note"] = "first stage"
        else:
            prev = pairs[i - 1][1]
            entry["conversion_from_previous_pct"] = (
                round(count / prev * 100, 2) if prev else None)
            entry["drop_off"] = round(prev - count, 2)
            if count > prev:
                entry["warning"] = ("count exceeds previous stage; check "
                                    "stage order or attribution")
        first = pairs[0][1]
        entry["conversion_from_first_pct"] = (
            round(count / first * 100, 2) if first else None)
        stages.append(entry)
    overall = (round(pairs[-1][1] / pairs[0][1] * 100, 2)
               if len(pairs) >= 2 and pairs[0][1] else None)
    return {"available": True, "basis": basis, "stages": stages,
            "overall_conversion_pct": overall}


def funnel_report(ds: Dataset) -> dict:
    if ds.has("stage") and ds.has("count"):
        order: list[str] = []
        agg: dict[str, float] = {}
        for r in ds.rows:
            if r.get("stage") is None or r.get("count") is None:
                continue
            s = str(r["stage"])
            if s not in agg:
                agg[s] = 0.0
                order.append(s)
            agg[s] += r["count"]
        if len(order) >= 2:
            return _stages([(s, agg[s]) for s in order],
                           "explicit stage + count columns, "
                           "first-appearance order")
        return {"available": False,
                "reason": "stage data has fewer than 2 stages"}
    t = totals(ds.rows, ds)
    pairs = [(name, t[name]) for name in
             ("impressions", "clicks", "conversions", "new_customers")
             if t.get(name) is not None]
    if len(pairs) >= 2:
        return _stages(pairs,
                       "aggregate campaign totals (summed rows), not "
                       "person-level tracking")
    return {"available": False,
            "reason": "needs either stage + count columns, or at least two "
                      "of impressions/clicks/conversions/new_customers"}
