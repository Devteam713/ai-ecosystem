"""Decision log + follow-up tracker.

Follow-ups come from decisions[].follow_ups and the top-level followups
section. Each open follow-up is flagged overdue / due-soon against
as-of; a missing owner or due date is flagged unavailable, never assumed.
"""
from __future__ import annotations

from .store import coverage, due_flags, is_closed, parse_date


def _followup(item, decision_id, as_of):
    due = parse_date(item.get("due") or item.get("deadline"), "follow-up due")
    closed = is_closed(item)
    flags = due_flags(due, as_of, closed)
    owner = item.get("owner") or item.get("assignee")
    return {
        "title": item.get("title") or item.get("task"),
        "decision_id": item.get("decision_id", decision_id),
        "owner": owner,
        "owner_unavailable_reason": None if owner else "no owner in the supplied data",
        "status": item.get("status", "open"),
        "closed": closed,
        "completed_on": item.get("completed_on"),
        **flags,
    }


def all_followups(ws, as_of):
    out = []
    for d in ws.get("decisions") or []:
        for fu in d.get("follow_ups") or []:
            out.append(_followup(fu, d.get("id"), as_of))
    for fu in ws.get("followups") or []:
        out.append(_followup(fu, fu.get("decision_id"), as_of))
    out.sort(key=lambda f: (f["closed"], f["days_until_due"]
                            if f["days_until_due"] is not None else 10**9,
                            str(f["title"] or "")))
    return out


def decision_log(ws, as_of):
    decisions = []
    for d in ws.get("decisions") or []:
        when = parse_date(d.get("date"), "decision date")
        fus = [_followup(fu, d.get("id"), as_of)
               for fu in d.get("follow_ups") or []]
        decisions.append({
            "id": d.get("id"), "title": d.get("title"),
            "decision": d.get("decision"),
            "decision_unavailable_reason": (None if d.get("decision")
                                            else "no decision text recorded"),
            "date": when.isoformat() if when else None,
            "owner": d.get("owner"),
            "follow_ups": fus,
            "open_follow_ups": sum(1 for f in fus if not f["closed"]),
            "overdue_follow_ups": sum(1 for f in fus if f["overdue"]),
        })
    decisions.sort(key=lambda d: d["date"] or "", reverse=True)
    fus = all_followups(ws, as_of)
    open_fus = [f for f in fus if not f["closed"]]
    return {
        "as_of": as_of.isoformat(),
        "coverage": coverage(ws),
        "decisions_recorded": len(decisions),
        "decisions": decisions,
        "followup_tracker": {
            "total": len(fus), "open": len(open_fus),
            "closed": len(fus) - len(open_fus),
            "overdue_open": sum(1 for f in open_fus if f["overdue"]),
            "due_soon_open": sum(1 for f in open_fus if f["due_soon"]),
            "missing_owner_open": sum(1 for f in open_fus if not f["owner"]),
            "missing_due_open": sum(1 for f in open_fus if f["due"] is None),
            "followups": fus,
        },
    }
