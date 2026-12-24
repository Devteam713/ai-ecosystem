"""Family events, gifts, contact cadence, notes. Local only; phone/email
masked in every output. No messages are sent and no gifts are bought."""
from __future__ import annotations
from datetime import date, timedelta
from .ingest import due_status, initials, mask, mask_email, num, parse_date, unavailable

__all__ = ["events_register", "gifts_register", "contacts_register", "notes_register"]

def _next_annual(d, as_of):
    try: cand = d.replace(year=as_of.year)
    except ValueError: cand = d.replace(year=as_of.year, day=28)  # Feb 29 -> Feb 28
    if cand < as_of:
        try: cand = d.replace(year=as_of.year + 1)
        except ValueError: cand = d.replace(year=as_of.year + 1, day=28)
    return cand

def events_register(data, as_of, window_days=30):
    rows = []
    for e in data.get("events") or []:
        d = parse_date(e["date"], "event date")
        nxt = _next_annual(d, as_of) if e.get("recurrence") == "annual" else d
        days = (nxt - as_of).days
        rows.append({"title": e["title"], "person": e.get("person"),
                     "person_initials": initials(e.get("person")) if e.get("person") else None,
                     "date": d.isoformat(), "next_occurrence": nxt.isoformat(),
                     "recurrence": e.get("recurrence"), "location": e.get("location"),
                     "days_until": days,
                     "status": "past" if days < 0 else ("upcoming" if days <= window_days else "future")})
    rows.sort(key=lambda r: r["next_occurrence"])
    counts = {k: sum(1 for r in rows if r["status"] == k) for k in ("past", "upcoming", "future")}
    return {"window_days": window_days, "counts": counts, "events": rows,
            "empty_state": None if rows else "no user-entered family events"}

def gifts_register(data, as_of, window_days=30):
    rows, known_budget, known_spent, known_remaining = [], 0.0, 0.0, 0.0
    missing_budget = missing_spent = 0
    for g in data.get("gifts") or []:
        budget, spent = num(g.get("budget"), "budget"), num(g.get("spent"), "spent")
        d = parse_date(g.get("date"), "gift date")
        status = g.get("status") or "idea"
        if budget is None: missing_budget += 1
        else: known_budget += budget
        if spent is None: missing_spent += 1
        else: known_spent += spent
        remaining = None
        if budget is not None and spent is not None:
            remaining = round(budget - spent, 2); known_remaining += remaining
        rows.append({"person": g["person"], "person_initials": initials(g["person"]),
                     "occasion": g.get("occasion"), "date": d.isoformat() if d else None,
                     "days_until": (d - as_of).days if d else None,
                     "budget": budget, "spent": spent, "remaining": remaining,
                     "status": status,
                     "overdue_not_given": bool(d and d < as_of and status != "given")})
    rows.sort(key=lambda r: (r["date"] is None, r["date"] or ""))
    counts = {k: sum(1 for r in rows if r["status"] == k) for k in ("idea", "bought", "wrapped", "given")}
    return {"window_days": window_days, "counts": counts,
            "overdue_not_given": sum(1 for r in rows if r["overdue_not_given"]),
            "budget_total": round(known_budget, 2) if rows and not missing_budget else unavailable(f"{missing_budget} gift(s) missing budget"),
            "known_budget_subtotal": round(known_budget, 2),
            "spent_total": round(known_spent, 2) if rows and not missing_spent else unavailable(f"{missing_spent} gift(s) missing spent amount"),
            "known_spent_subtotal": round(known_spent, 2),
            "known_remaining_subtotal": round(known_remaining, 2),
            "gifts": rows, "empty_state": None if rows else "no user-entered gifts"}

def contacts_register(data, as_of, window_days=14):
    rows = []
    for c in data.get("contacts") or []:
        last = parse_date(c.get("last_contact"), "last_contact")
        cadence = c.get("cadence_days")
        nxt = last + timedelta(days=cadence) if last and cadence else None
        days = (nxt - as_of).days if nxt else None
        rows.append({"name": c["name"], "initials": initials(c["name"]),
                     "relation": c.get("relation"), "cadence_days": cadence,
                     "last_contact": last.isoformat() if last else None,
                     "next_due": nxt.isoformat() if nxt else None, "days_until": days,
                     "status": due_status(days, window_days),
                     "phone_masked": mask(c.get("phone")), "email_masked": mask_email(c.get("email")),
                     "reminder_draft_only": True, "message_sent": False,
                     "approval_required": True})
    rows.sort(key=lambda r: (r["next_due"] is None, r["next_due"] or ""))
    counts = {k: sum(1 for r in rows if r["status"] == k) for k in ("overdue", "due_soon", "ok", "unavailable")}
    return {"window_days": window_days, "counts": counts, "contacts": rows,
            "note": "reminders are drafts only; nothing is sent without Erik's approval",
            "empty_state": None if rows else "no user-entered contacts"}

def notes_register(data, as_of):
    rows = [{"person": n.get("person"),
             "person_initials": initials(n.get("person")) if n.get("person") else None,
             "date": n.get("date"), "text": n["text"]} for n in data.get("notes") or []]
    rows.sort(key=lambda r: r["date"] or "", reverse=True)
    return {"count": len(rows), "notes": rows,
            "empty_state": None if rows else "no user-entered family notes"}
