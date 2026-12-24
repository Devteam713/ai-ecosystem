"""Reliability backlog prioritization: impact/effort heuristic on supplied
scores. Items missing impact or effort are unranked, never scored by guess."""
from __future__ import annotations
from .ingest import coverage, get, parse_number, unavailable

def _quadrant(impact, effort):
    if impact >= 4 and effort <= 2:
        return "quick_win"
    if impact >= 4:
        return "major_project"
    if effort <= 2:
        return "fill_in"
    return "deprioritize"

def prioritize_backlog(ds):
    data = ds["data"]
    items_in = data.get("items") if isinstance(data.get("items"), list) else []
    ranked, unranked = [], []
    for it in items_in:
        if not isinstance(it, dict):
            continue
        title = get(it, "title", "name") or unavailable("title not supplied")
        impact = parse_number(get(it, "impact"))
        effort = parse_number(get(it, "effort"))
        entry = {"title": title,
                 "impact": impact if impact is not None else unavailable("impact not supplied"),
                 "effort": effort if effort is not None else unavailable("effort not supplied"),
                 "service": get(it, "service") or unavailable("service not supplied")}
        if impact is None or effort is None or effort <= 0 or not 1 <= impact <= 5 \
                or not 1 <= effort <= 5:
            entry["reason"] = ("impact/effort must both be supplied on a 1-5 scale; "
                               "not estimated")
            unranked.append(entry)
            continue
        entry["priority_score"] = round(impact / effort, 3)
        entry["quadrant"] = _quadrant(impact, effort)
        ranked.append(entry)
    ranked.sort(key=lambda e: (-e["priority_score"], -e["impact"], e["effort"],
                               str(e["title"])))
    for i, e in enumerate(ranked, 1):
        e["rank"] = i
    return {
        "coverage": coverage(ds),
        "basis": "priority_score = impact/effort, a labeled heuristic on supplied "
                 "1-5 scores; ties broken by higher impact, then lower effort",
        "ranked": ranked,
        "unranked_incomplete": unranked,
        "quick_wins": [e["title"] for e in ranked if e["quadrant"] == "quick_win"],
        "note": "Ranking only. Implementing any item that changes infrastructure "
                "needs explicit authorization; this agent changes nothing.",
    }
