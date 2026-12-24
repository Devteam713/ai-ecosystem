"""Toil-log analysis from supplied entries. Hours are as supplied (or
occurrences x minutes, both supplied); missing hours are incomplete,
never estimated."""
from __future__ import annotations
from .ingest import coverage, get, parse_bool, parse_number, unavailable

def _hours(e):
    direct = parse_number(get(e, "hours_per_week"))
    if direct is not None:
        return direct, "hours_per_week supplied"
    occ = parse_number(get(e, "occurrences_per_week"))
    mins = parse_number(get(e, "minutes_each", "minutes_per_occurrence"))
    if occ is not None and mins is not None:
        return occ * mins / 60, "occurrences_per_week x minutes_each (both supplied)"
    return None, None

def toil_analysis(ds):
    data = ds["data"]
    entries_in = data.get("entries") if isinstance(data.get("entries"), list) else []
    capacity = parse_number(get(data, "team_capacity_hours_per_week",
                                "capacity_hours_per_week"))
    ranked, incomplete = [], []
    for e in entries_in:
        if not isinstance(e, dict):
            continue
        task = get(e, "task", "name") or unavailable("task not supplied")
        hours, basis = _hours(e)
        entry = {"task": task,
                 "category": get(e, "category") or unavailable("category not supplied"),
                 "automatable": parse_bool(get(e, "automatable")),
                 "hours_per_week": round(hours, 2) if hours is not None
                 else unavailable("hours_per_week (or occurrences+minutes) "
                                  "not supplied"),
                 "basis": basis or "unavailable"}
        (ranked if hours is not None else incomplete).append(entry)
    ranked.sort(key=lambda e: -e["hours_per_week"])
    total = round(sum(e["hours_per_week"] for e in ranked), 2)
    automatable = round(sum(e["hours_per_week"] for e in ranked
                            if e["automatable"] is True), 2)
    by_category = {}
    for e in ranked:
        cat = e["category"] if isinstance(e["category"], str) else "uncategorized"
        by_category[cat] = round(by_category.get(cat, 0) + e["hours_per_week"], 2)
    return {
        "coverage": coverage(ds),
        "basis": "supplied toil log only; annualized = weekly x 52, labeled arithmetic",
        "entries_ranked_by_hours": ranked,
        "incomplete_entries": incomplete,
        "total_toil_hours_per_week": total,
        "total_toil_hours_per_year": round(total * 52, 1),
        "automatable_hours_per_week": automatable,
        "automatable_share_pct": round(automatable / total * 100, 1) if total
        else unavailable("no toil hours supplied"),
        "hours_by_category": by_category,
        "team_capacity_hours_per_week": capacity if capacity is not None
        else unavailable("team capacity not supplied"),
        "toil_share_of_capacity_pct": round(total / capacity * 100, 2)
        if capacity else unavailable("team capacity not supplied; share not estimated"),
        "top_task": ranked[0]["task"] if ranked else unavailable("no complete entries"),
    }
