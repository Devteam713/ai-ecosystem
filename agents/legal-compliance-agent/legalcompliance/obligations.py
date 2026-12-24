"""Obligation / deadline tracker. Overdue means: due_date before as_of
and supplied status is not a completed state. No due date = deadline
unavailable, listed separately, never assumed."""
from __future__ import annotations

from datetime import date, timedelta

from .ingest import Register, parse_date, rows, unavailable

DONE = {"done", "completed", "complete", "closed", "satisfied", "waived"}


def obligation_tracker(reg: Register, as_of: date, window_days: int = 30) -> dict:
    if reg.section("obligations") is None:
        return {"available": False, **unavailable(
            "no 'obligations' section in register")}
    views = []
    for o in rows(reg, "obligations"):
        due = parse_date(o.get("due_date"))
        status = str(o.get("status") or "").strip().lower() or None
        if status in DONE:
            state = "completed"
        elif due is None:
            state = "no_due_date"
        elif due < as_of:
            state = "overdue"
        elif due <= as_of + timedelta(days=window_days):
            state = "due_soon"
        else:
            state = "upcoming"
        views.append({
            "id": o.get("id"), "title": o.get("title"),
            "contract_id": o.get("contract_id"), "owner": o.get("owner"),
            "due_date": due.isoformat() if due else None,
            "days_until_due": (due - as_of).days if due else None,
            "status_supplied": status, "state": state,
            "recurrence": o.get("recurrence"),
            "missing_fields": [f for f, v in
                               (("title", o.get("title")),
                                ("owner", o.get("owner")),
                                ("due_date", due)) if not v],
        })
    by_state: dict[str, int] = {}
    open_by_owner: dict[str, int] = {}
    for v in views:
        by_state[v["state"]] = by_state.get(v["state"], 0) + 1
        if v["state"] != "completed":
            owner = v["owner"] or "(no owner supplied)"
            open_by_owner[owner] = open_by_owner.get(owner, 0) + 1
    dated = sorted((v for v in views if v["due_date"]),
                   key=lambda v: v["due_date"])
    return {
        "available": True, "as_of": as_of.isoformat(),
        "window_days": window_days, "total": len(views),
        "by_state": by_state,
        "overdue": [v for v in dated if v["state"] == "overdue"],
        "due_soon": [v for v in dated if v["state"] == "due_soon"],
        "no_due_date": [v for v in views if v["state"] == "no_due_date"],
        "open_by_owner": open_by_owner,
        "obligations": views,
        "note": "Recurrence is recorded as supplied; future occurrences "
                "are not generated or inferred.",
    }
