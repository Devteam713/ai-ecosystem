"""Delegation tracker: who owns what, overdue/due-soon flags, workload
per assignee, stale items (open with no update in >7 days when an
updated_on/delegated_on date exists; otherwise staleness is unavailable).
"""
from __future__ import annotations

from .store import coverage, due_flags, is_closed, parse_date

STALE_DAYS = 7


def delegation_tracker(ws, as_of):
    items = []
    for d in ws.get("delegations") or []:
        due = parse_date(d.get("due") or d.get("deadline"), "delegation due")
        closed = is_closed(d)
        assignee = d.get("assignee") or d.get("owner")
        last_touch = parse_date(d.get("updated_on") or d.get("delegated_on"),
                                "delegation updated_on")
        if closed:
            stale, stale_reason = False, None
        elif last_touch is None:
            stale, stale_reason = None, ("no updated_on/delegated_on date; "
                                         "staleness unavailable")
        else:
            stale = (as_of - last_touch).days > STALE_DAYS
            stale_reason = None
        items.append({
            "id": d.get("id"),
            "task": d.get("task") or d.get("title"),
            "assignee": assignee,
            "assignee_unavailable_reason": (None if assignee else
                                            "no assignee in the supplied data"),
            "status": d.get("status", "open"), "closed": closed,
            "delegated_on": d.get("delegated_on"),
            "completed_on": d.get("completed_on"),
            "stale": stale, "stale_unavailable_reason": stale_reason,
            **due_flags(due, as_of, closed),
        })
    items.sort(key=lambda i: (i["closed"], i["days_until_due"]
                              if i["days_until_due"] is not None else 10**9,
                              str(i["task"] or "")))
    open_items = [i for i in items if not i["closed"]]
    workload = {}
    for i in open_items:
        key = i["assignee"] or "(unassigned - unavailable)"
        w = workload.setdefault(key, {"open": 0, "overdue": 0, "due_soon": 0})
        w["open"] += 1
        w["overdue"] += 1 if i["overdue"] else 0
        w["due_soon"] += 1 if i["due_soon"] else 0
    return {
        "as_of": as_of.isoformat(),
        "coverage": coverage(ws),
        "total": len(items), "open": len(open_items),
        "closed": len(items) - len(open_items),
        "overdue_open": sum(1 for i in open_items if i["overdue"]),
        "due_soon_open": sum(1 for i in open_items if i["due_soon"]),
        "stale_open": sum(1 for i in open_items if i["stale"]),
        "missing_assignee_open": sum(1 for i in open_items if not i["assignee"]),
        "missing_due_open": sum(1 for i in open_items if i["due"] is None),
        "workload_by_assignee": dict(sorted(workload.items())),
        "delegations": items,
        "method": f"stale = open and last update > {STALE_DAYS} days before as-of",
    }
