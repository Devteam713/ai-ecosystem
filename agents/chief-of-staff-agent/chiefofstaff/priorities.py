"""Priorities board: goals + projects ranked Eisenhower-style.

Quadrants: Q1 urgent+important (do first), Q2 important, not urgent
(schedule), Q3 urgent, not important (delegate), Q4 neither
(deprioritize). Urgency: explicit `urgent` flag wins; otherwise derived
from deadline (overdue or due within 7 days). Importance: explicit
`important` flag wins; otherwise derived from `impact` >= 4 (1-5 scale).
If neither signal exists the quadrant is unavailable with a reason --
it is never guessed. Ranking: quadrant, then overdue/soonest deadline,
then impact descending, then title. Closed items leave the board but
are counted.
"""
from __future__ import annotations

from .store import coverage, is_closed, parse_date

QUADRANTS = {
    "Q1": "urgent + important - do first",
    "Q2": "important, not urgent - schedule",
    "Q3": "urgent, not important - delegate",
    "Q4": "neither urgent nor important - deprioritize",
}
URGENT_WINDOW_DAYS = 7


def _importance(item):
    if isinstance(item.get("important"), bool):
        return item["important"], "explicit important flag"
    impact = item.get("impact")
    if isinstance(impact, (int, float)) and not isinstance(impact, bool):
        return impact >= 4, f"derived from impact {impact} (>=4 is important)"
    return None, None


def _urgency(item, deadline, as_of):
    if isinstance(item.get("urgent"), bool):
        return item["urgent"], "explicit urgent flag"
    if deadline is not None:
        delta = (deadline - as_of).days
        return delta <= URGENT_WINDOW_DAYS, (
            f"derived from deadline ({delta} days from as-of; "
            f"urgent if <= {URGENT_WINDOW_DAYS})")
    return None, None


def board_item(item, kind, as_of):
    deadline = parse_date(item.get("deadline") or item.get("due"),
                          f"{kind} deadline")
    important, imp_basis = _importance(item)
    urgent, urg_basis = _urgency(item, deadline, as_of)
    if important is None or urgent is None:
        missing = [n for n, v in (("importance", important),
                                  ("urgency", urgent)) if v is None]
        quadrant, reason = None, (
            f"cannot rank: no {' or '.join(missing)} signal "
            "(set important/impact and urgent/deadline)")
    else:
        quadrant = {(True, True): "Q1", (True, False): "Q2",
                    (False, True): "Q3", (False, False): "Q4"}[(important, urgent)]
        reason = None
    delta = None if deadline is None else (deadline - as_of).days
    return {
        "id": item.get("id"), "kind": kind,
        "title": item.get("title") or item.get("name"),
        "status": item.get("status", "open"),
        "goal_id": item.get("goal_id"),
        "deadline": deadline.isoformat() if deadline else None,
        "days_until_deadline": delta,
        "overdue": (delta is not None and delta < 0),
        "important": important, "importance_basis": imp_basis,
        "urgent": urgent, "urgency_basis": urg_basis,
        "impact": item.get("impact"),
        "quadrant": quadrant,
        "quadrant_label": QUADRANTS.get(quadrant),
        "unavailable_reason": reason,
    }


def priorities_board(ws, as_of):
    items, closed = [], 0
    for kind, section in (("goal", "goals"), ("project", "projects")):
        for item in ws.get(section) or []:
            if is_closed(item):
                closed += 1
                continue
            items.append(board_item(item, kind, as_of))

    def sort_key(it):
        q = {"Q1": 0, "Q2": 1, "Q3": 2, "Q4": 3}.get(it["quadrant"], 4)
        delta = it["days_until_deadline"]
        impact = it["impact"] if isinstance(it["impact"], (int, float)) else 0
        return (q, delta if delta is not None else 10**9, -impact,
                str(it["title"] or ""))

    items.sort(key=sort_key)
    for rank, it in enumerate(items, 1):
        it["rank"] = rank
    by_quadrant = {q: [it["id"] for it in items if it["quadrant"] == q]
                   for q in QUADRANTS}
    unranked = [it["id"] for it in items if it["quadrant"] is None]
    return {
        "as_of": as_of.isoformat(),
        "coverage": coverage(ws),
        "open_items": len(items),
        "closed_items_excluded": closed,
        "overdue_open": sum(1 for it in items if it["overdue"]),
        "by_quadrant": by_quadrant,
        "unranked_ids": unranked,
        "board": items,
        "method": ("Eisenhower quadrants; urgency explicit or deadline "
                   f"<= {URGENT_WINDOW_DAYS} days; importance explicit or "
                   "impact >= 4; ranked quadrant, deadline, impact."),
    }
