"""Logistics/fulfillment flow analysis over supplied shipments.

Distinct from inventory-warehouse (stock levels): outbound shipment
on-time/late, carrier SLA rollups, cost per unit. Books nothing,
contacts nobody; region-level data only."""
from __future__ import annotations
import statistics
from datetime import date
from .common import (UNAVAILABLE, clean_rows, counts, coverage, num,
                     parse_date, rows_from, text)
AGENT = "logistics-fulfillment-agent"
NEXT_ACTION = ("approval-gated: Erik decides any carrier claim, reroute, "
               "or customer message outside this agent")

def _finish(synthetic, as_of, raw, rows, refused, invalid, dupes, fields,
            summary, items_key, items, queue, boundary, limits):
    return {
        "agent": AGENT,
        "data_label": ("SYNTHETIC sample data - not Erik's real data"
                       if synthetic else "supplied data"),
        "boundary": boundary,
        "approval_required": True,
        "executed": False,
        "as_of": as_of.isoformat(),
        "coverage": {"rows_supplied": len(raw), "rows_accepted": len(rows),
                     "rows_refused_secret_shaped": refused,
                     "rows_invalid": invalid, "duplicates_skipped": dupes,
                     "fields": coverage(rows, fields)},
        "summary": summary,
        items_key: items,
        "priority_queue": queue,
        "honest_limits": limits,
    }

def _dedupe(rows, *id_names):
    seen, kept, dupes = set(), [], 0
    for r in rows:
        key = (text(r, *id_names) or "").lower()
        if key and key in seen:
            dupes += 1
            continue
        if key:
            seen.add(key)
        kept.append(r)
    return kept, dupes

def _queue(items, key="id"):
    return [{"id": i.get(key, UNAVAILABLE),
             "priority_score": i["priority_score"],
             "flags": i.get("flags", []),
             "next_action": NEXT_ACTION}
            for i in sorted((i for i in items if i["priority_score"] > 0),
                            key=lambda i: -i["priority_score"])]

def analyze(data, as_of=None, synthetic=False):
    as_of = as_of or date.today()
    raw = rows_from(data, ("shipments", "records", "data"))
    rows, refused, invalid = clean_rows(raw)
    rows, dupes = _dedupe(rows, "id", "shipment_id")
    fields = {"id": ("id",), "carrier": ("carrier",), "status": ("status",),
              "promised_date": ("promised_date",),
              "delivered_date": ("delivered_date",),
              "units": ("units",), "cost": ("cost",)}
    cpu_values = [num(r.get("cost")) / num(r.get("units")) for r in rows
                  if num(r.get("cost")) is not None
                  and num(r.get("units"))]
    median_cpu = statistics.median(cpu_values) if cpu_values else None
    items = []
    for r in rows:
        status = (text(r, "status") or "").lower().replace(" ", "_") or None
        shipped = parse_date(r.get("shipped_date"))
        promised = parse_date(r.get("promised_date"))
        delivered = parse_date(r.get("delivered_date"))
        units, cost = num(r.get("units")), num(r.get("cost"))
        cpu = round(cost / units, 2) if cost is not None and units else None
        on_time = None
        if delivered and promised:
            on_time = delivered <= promised
        transit = (delivered - shipped).days if delivered and shipped else None
        overdue_days = 0
        flags = []
        if delivered and promised and delivered > promised:
            flags.append("delivered_late")
        if not delivered and promised and promised < as_of:
            overdue_days = (as_of - promised).days
            flags.append("in_transit_overdue")
        if delivered and not promised:
            flags.append("promised_date_unavailable")
        if cpu is not None and median_cpu and cpu > 2 * median_cpu:
            flags.append("cost_per_unit_outlier")
        priority = round((40 if "delivered_late" in flags else 0)
                         + overdue_days * 5
                         + (20 if "cost_per_unit_outlier" in flags else 0), 2)
        items.append({
            "id": text(r, "id", "shipment_id") or UNAVAILABLE,
            "carrier": text(r, "carrier") or UNAVAILABLE,
            "status": status or UNAVAILABLE,
            "region": text(r, "region") or UNAVAILABLE,
            "on_time": on_time if on_time is not None else UNAVAILABLE,
            "transit_days": transit if transit is not None else UNAVAILABLE,
            "in_transit_overdue_days": overdue_days,
            "units": units if units is not None else UNAVAILABLE,
            "cost": cost if cost is not None else UNAVAILABLE,
            "cost_per_unit": cpu if cpu is not None else UNAVAILABLE,
            "flags": flags, "priority_score": priority})
    carriers = {}
    for i in items:
        c = carriers.setdefault(i["carrier"], {
            "shipments": 0, "delivered_with_promise": 0, "on_time": 0,
            "transit_days": []})
        c["shipments"] += 1
        if isinstance(i["on_time"], bool):
            c["delivered_with_promise"] += 1
            c["on_time"] += i["on_time"]
        if isinstance(i["transit_days"], int):
            c["transit_days"].append(i["transit_days"])
    for c in carriers.values():
        c["on_time_pct"] = (round(100 * c["on_time"]
                                  / c["delivered_with_promise"], 2)
                            if c["delivered_with_promise"] else UNAVAILABLE)
        c["mean_transit_days"] = (round(sum(c["transit_days"])
                                        / len(c["transit_days"]), 2)
                                  if c["transit_days"] else UNAVAILABLE)
        del c["transit_days"]
    rated = [i for i in items if isinstance(i["on_time"], bool)]
    summary = {
        "shipments": len(items),
        "statuses": counts(i["status"] for i in items),
        "on_time_pct_delivered_with_promise": (
            round(100 * sum(i["on_time"] for i in rated) / len(rated), 2)
            if rated else UNAVAILABLE),
        "delivered_late": sum(1 for i in items
                              if "delivered_late" in i["flags"]),
        "in_transit_overdue": sum(1 for i in items
                                  if "in_transit_overdue" in i["flags"]),
        "median_cost_per_unit": round(median_cpu, 2) if median_cpu
            else UNAVAILABLE,
        "by_carrier": carriers,
    }
    return _finish(synthetic, as_of, raw, rows, refused, invalid, dupes,
                   fields, summary, "shipments", items, _queue(items),
                   "supplied shipment records only, region-level; "
                   "nothing booked, labeled, or messaged by this agent",
                   ["Analyzes supplied records only; cannot track "
                    "packages or confirm delivery.",
                    "Carrier comparisons depend on supplied mix; "
                    "denominators always shown."])
