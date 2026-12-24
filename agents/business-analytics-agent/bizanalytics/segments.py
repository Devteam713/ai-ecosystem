"""Segment breakdowns (month / product / channel) and customer cohorts."""
from __future__ import annotations

from collections import defaultdict

from .ingest import Dataset
from .kpis import _r, unavailable


def _segment(ds: Dataset, key_fn, label: str) -> dict:
    groups: dict[str, dict] = {}
    total_revenue = sum(ds.values("amount"))
    for r in ds.rows:
        key = key_fn(r)
        if key is None:
            continue
        g = groups.setdefault(key, {"segment": key, "revenue": 0.0,
                                    "cost": 0.0, "has_cost": False,
                                    "transactions": 0, "quantity": 0.0,
                                    "customers": set()})
        g["transactions"] += 1
        if r.get("amount") is not None:
            g["revenue"] += r["amount"]
        if r.get("cost") is not None:
            g["cost"] += r["cost"]
            g["has_cost"] = True
        if r.get("quantity") is not None:
            g["quantity"] += r["quantity"]
        if r.get("customer_id") is not None:
            g["customers"].add(r["customer_id"])
    if not groups:
        return {"available": False,
                "reason": f"no {label} values present in mapped data"}
    rows = []
    for g in groups.values():
        row = {"segment": g["segment"], "revenue": _r(g["revenue"]),
               "revenue_share_pct": (_r(g["revenue"] / total_revenue * 100)
                                     if total_revenue else None),
               "transactions": g["transactions"],
               "avg_order_value": _r(g["revenue"] / g["transactions"]),
               "quantity": _r(g["quantity"]) if g["quantity"] else None,
               "unique_customers": len(g["customers"]) or None,
               "gross_margin_pct": None}
        if g["has_cost"] and g["revenue"]:
            row["gross_margin_pct"] = _r(
                (g["revenue"] - g["cost"]) / g["revenue"] * 100)
        rows.append(row)
    rows.sort(key=lambda x: x["revenue"], reverse=True)
    return {"available": True, "by": label, "segments": rows}


def segment_breakdowns(ds: Dataset, by: str | None = None) -> dict:
    """by: month|product|channel|cohort, or None for all four."""
    builders = {
        "month": lambda: _segment(
            ds, lambda r: r["date"].strftime("%Y-%m") if r.get("date")
            else None, "month"),
        "product": lambda: _segment(ds, lambda r: r.get("product"), "product"),
        "channel": lambda: _segment(ds, lambda r: r.get("channel"), "channel"),
        "cohort": lambda: cohorts(ds),
    }
    if by is not None:
        if by not in builders:
            raise ValueError(f"unknown segment {by!r}; use one of "
                             + ", ".join(builders))
        return {by: builders[by]()}
    return {name: fn() for name, fn in builders.items()}


def cohorts(ds: Dataset) -> dict:
    """Cohort = month a customer was first seen. Reports cohort size,
    observed revenue and repeat rate. Retention-over-time is not claimed:
    it needs a stated activity window per cohort age."""
    if not (ds.has("customer_id") and ds.has("date")):
        return unavailable("cohorts need customer_id + date fields")
    first: dict[str, object] = {}
    for r in ds.rows:
        cid, d = r.get("customer_id"), r.get("date")
        if cid is not None and d is not None:
            if cid not in first or d < first[cid]:
                first[cid] = d
    agg: dict[str, dict] = {}
    txns: dict[str, int] = defaultdict(int)
    for r in ds.rows:
        cid = r.get("customer_id")
        if cid is None or cid not in first:
            continue
        txns[cid] += 1
        key = first[cid].strftime("%Y-%m")
        g = agg.setdefault(key, {"cohort": key, "customers": set(),
                                 "revenue": 0.0, "transactions": 0})
        g["customers"].add(cid)
        g["transactions"] += 1
        if r.get("amount") is not None:
            g["revenue"] += r["amount"]
    rows = []
    for key in sorted(agg):
        g = agg[key]
        n = len(g["customers"])
        repeat = sum(1 for c in g["customers"] if txns[c] > 1)
        rows.append({"cohort": key, "customers": n,
                     "revenue": _r(g["revenue"]),
                     "revenue_per_customer": _r(g["revenue"] / n) if n else None,
                     "transactions": g["transactions"],
                     "repeat_rate_pct": _r(repeat / n * 100) if n else None})
    return {"available": True, "by": "cohort",
            "definition": "cohort = month customer first seen in this dataset",
            "segments": rows}
