"""Event budget: planned vs actual, variance, coverage of actuals.

An item with no 'actual' yet contributes to planned totals only; its
variance is unavailable, not zero. Totals state how many items have
actuals so a partial actual total is never read as final spend.
"""
from __future__ import annotations
from collections import defaultdict


def _money(v):
    return round(float(v), 2)


def add_budget_item(event: dict, item: str, planned: float,
                    category: str = "", actual: float | None = None,
                    vendor: str = "") -> dict:
    if not item.strip():
        raise ValueError("budget item name is required")
    if planned < 0 or (actual is not None and actual < 0):
        raise ValueError("planned/actual amounts cannot be negative")
    entry = {"item": item, "planned": _money(planned)}
    if category:
        entry["category"] = category
    if actual is not None:
        entry["actual"] = _money(actual)
    if vendor:
        entry["vendor"] = vendor
    event.setdefault("budget", []).append(entry)
    return entry


def budget_summary(event: dict) -> dict:
    rows = event.get("budget")
    if rows is None:
        return {"available": False, "reason": "event has no 'budget' list",
                "event": event.get("name")}
    items, by_cat = [], defaultdict(lambda: {"planned": 0.0, "actual": 0.0,
                                              "items": 0, "with_actual": 0})
    planned_total = actual_total = planned_with_actual = 0.0
    with_actual = 0
    for r in rows:
        planned = r.get("planned")
        actual = r.get("actual")
        row = {"item": r.get("item"), "category": r.get("category"),
               "vendor": r.get("vendor"),
               "planned": _money(planned) if planned is not None else None,
               "actual": _money(actual) if actual is not None else None}
        if planned is not None and actual is not None:
            row["variance"] = _money(actual - planned)  # + = over budget
            row["variance_pct"] = (round(100 * (actual - planned) / planned, 2)
                                   if planned else None)
            row["over_budget"] = actual > planned
            with_actual += 1
            actual_total += actual
            planned_with_actual += planned
        else:
            row["variance"] = None
            row["variance_note"] = ("unavailable: no actual recorded yet"
                                    if planned is not None else
                                    "unavailable: no planned amount recorded")
        if planned is not None:
            planned_total += planned
        cat = by_cat[r.get("category") or "uncategorized"]
        cat["items"] += 1
        if planned is not None:
            cat["planned"] += planned
        if actual is not None:
            cat["actual"] += actual
            cat["with_actual"] += 1
        items.append(row)
    return {"available": True, "event": event.get("name"),
            "item_count": len(rows), "items_with_actual": with_actual,
            "planned_total": _money(planned_total),
            "actual_total_recorded": _money(actual_total),
            "variance_on_recorded": (_money(actual_total - planned_with_actual)
                                     if with_actual else None),
            "variance_note": (f"actuals recorded for {with_actual}/{len(rows)} "
                              "items; actual_total_recorded is partial until "
                              "all items have actuals" if with_actual < len(rows)
                              else "actuals recorded for all items"),
            "over_budget_items": [i["item"] for i in items
                                  if i.get("over_budget")],
            "by_category": {k: {"planned": _money(v["planned"]),
                                "actual": _money(v["actual"]),
                                "items": v["items"],
                                "with_actual": v["with_actual"]}
                            for k, v in sorted(by_cat.items())},
            "items": items}
