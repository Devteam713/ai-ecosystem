"""Weekly review generator: what closed, what slipped, what is next.

Window = the 7 days ending on as-of (inclusive). Items without the date
needed to place them in the window are counted as date-unavailable, not
assumed in or out.
"""
from __future__ import annotations

from datetime import timedelta

from .decisions import all_followups
from .delegations import delegation_tracker
from .priorities import priorities_board
from .store import coverage, is_closed, parse_date


def _in_window(d, start, as_of):
    return d is not None and start <= d <= as_of


def weekly_review(ws, as_of):
    start = as_of - timedelta(days=6)
    completed, undated_closed = [], 0
    for kind, section in (("goal", "goals"), ("project", "projects"),
                          ("delegation", "delegations")):
        for item in ws.get(section) or []:
            if not is_closed(item):
                continue
            done_on = parse_date(item.get("completed_on"), "completed_on")
            if done_on is None:
                undated_closed += 1
            elif _in_window(done_on, start, as_of):
                completed.append({"kind": kind, "id": item.get("id"),
                                  "title": item.get("title") or item.get("task"),
                                  "completed_on": done_on.isoformat()})
    decisions_this_week, undated_decisions = [], 0
    for d in ws.get("decisions") or []:
        when = parse_date(d.get("date"), "decision date")
        if when is None:
            undated_decisions += 1
        elif _in_window(when, start, as_of):
            decisions_this_week.append({"id": d.get("id"), "title": d.get("title"),
                                        "date": when.isoformat(),
                                        "owner": d.get("owner")})
    board = priorities_board(ws, as_of)
    fus = all_followups(ws, as_of)
    deleg = delegation_tracker(ws, as_of)
    next_deadlines = [it for it in board["board"]
                      if it["days_until_deadline"] is not None
                      and 0 <= it["days_until_deadline"] <= 7]
    return {
        "as_of": as_of.isoformat(),
        "window": {"start": start.isoformat(), "end": as_of.isoformat(),
                   "days": 7},
        "coverage": coverage(ws),
        "completed_this_week": completed,
        "completed_count": len(completed),
        "closed_without_completed_on_date": undated_closed,
        "decisions_this_week": decisions_this_week,
        "decisions_without_date": undated_decisions,
        "overdue": {
            "priorities": [it["id"] for it in board["board"] if it["overdue"]],
            "followups_open": sum(1 for f in fus if f["overdue"]),
            "delegations_open": deleg["overdue_open"],
        },
        "top_priorities": board["board"][:5],
        "deadlines_next_7_days": next_deadlines,
        "followups_due_soon_open": sum(1 for f in fus if f["due_soon"]),
        "delegations": {"open": deleg["open"], "stale_open": deleg["stale_open"],
                        "workload_by_assignee": deleg["workload_by_assignee"]},
        "unranked_priorities": board["unranked_ids"],
        "method": ("7-day window ending as-of; undated closed items and "
                   "decisions are counted separately, never assumed in-window"),
    }
