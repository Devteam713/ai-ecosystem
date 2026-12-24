"""Errand queue, shopping budget estimate from supplied prices,
appointment booking DRAFTS (approval-gated, booked is always False -
this agent never books anything), recurring errands."""
from __future__ import annotations
from datetime import timedelta
from .ingest import due_status, num, parse_date, unavailable

__all__ = ["queue_register", "shopping_register", "appointments_register", "recurring_register"]
PRIO = {"high": 0, "medium": 1, "low": 2}

def _errand_row(e, as_of, window_days):
    due = parse_date(e.get("due"), "due")
    status = e.get("status") or "open"
    days = (due - as_of).days if due else None
    return {"title": e["title"], "priority": e.get("priority") or "medium",
            "category": e.get("category"), "status": status,
            "due": due.isoformat() if due else None, "days_until": days,
            "due_status": "done" if status == "done" else due_status(days, window_days),
            "recurring_days": e.get("recurring_days"), "notes": e.get("notes")}

def queue_register(data, as_of, window_days=7):
    rows = [_errand_row(e, as_of, window_days) for e in data.get("errands") or []]
    open_rows = [r for r in rows if r["status"] == "open"]
    open_rows.sort(key=lambda r: (PRIO[r["priority"]], r["due"] is None, r["due"] or ""))
    return {"window_days": window_days,
            "counts": {k: sum(1 for r in rows if r["status"] == k) for k in ("open", "done", "deferred")},
            "overdue_open": sum(1 for r in open_rows if r["due_status"] == "overdue"),
            "queue": open_rows,
            "done": [r for r in rows if r["status"] == "done"],
            "deferred": [r for r in rows if r["status"] == "deferred"],
            "empty_state": None if rows else "no user-entered errands"}

def shopping_register(data, as_of):
    rows, known_total, known_remaining, missing = [], 0.0, 0.0, 0
    for s in data.get("shopping") or []:
        qty = s.get("qty") if s.get("qty") is not None else 1
        price = num(s.get("unit_price"), "unit_price")
        line = round(qty * price, 2) if price is not None else None
        if line is None: missing += 1
        else:
            known_total += line
            if not s.get("bought"): known_remaining += line
        rows.append({"item": s["item"], "qty": qty, "unit_price": price,
                     "line_estimate": line, "store": s.get("store"),
                     "bought": bool(s.get("bought"))})
    return {"items": len(rows), "bought": sum(1 for r in rows if r["bought"]),
            "budget_estimate": round(known_total, 2) if rows and not missing
                else unavailable(f"{missing} item(s) missing a supplied unit_price"),
            "known_estimate_subtotal": round(known_total, 2),
            "known_remaining_subtotal": round(known_remaining, 2),
            "note": "estimate from user-supplied prices only; no live prices are fetched and nothing is ordered",
            "shopping": rows,
            "empty_state": None if rows else "no user-entered shopping items"}

def appointments_register(data, as_of):
    rows = []
    for a in data.get("appointments") or []:
        d = parse_date(a.get("proposed_date"), "proposed_date")
        rows.append({"title": a["title"], "provider": a.get("provider"),
                     "proposed_date": d.isoformat() if d else None,
                     "proposed_time": a.get("proposed_time"), "notes": a.get("notes"),
                     "status": "draft", "booked": False, "approval_required": True,
                     "input_claimed_booked": bool(a.get("booked")),
                     "warning": ("input claimed booked=true; overridden - this agent never books, "
                                 "confirm the real booking yourself") if a.get("booked") else None})
    rows.sort(key=lambda r: (r["proposed_date"] is None, r["proposed_date"] or ""))
    return {"drafts": len(rows), "booked": 0, "appointments": rows,
            "note": "booking drafts only; booked is always false here - Erik books/confirms himself after approval",
            "empty_state": None if rows else "no user-entered appointment drafts"}

def recurring_register(data, as_of, window_days=7):
    rows = []
    for e in data.get("errands") or []:
        if not e.get("recurring_days"): continue
        base = parse_date(e.get("last_done"), "last_done") or parse_date(e.get("due"), "due")
        nxt = base + timedelta(days=e["recurring_days"]) if base and (e.get("status") == "done" or e.get("last_done")) else parse_date(e.get("due"), "due")
        days = (nxt - as_of).days if nxt else None
        rows.append({"title": e["title"], "priority": e.get("priority") or "medium",
                     "recurring_days": e["recurring_days"], "status": e.get("status") or "open",
                     "next_due": nxt.isoformat() if nxt else None, "days_until": days,
                     "due_status": due_status(days, window_days)})
    rows.sort(key=lambda r: (r["next_due"] is None, r["next_due"] or ""))
    return {"window_days": window_days, "recurring": rows,
            "empty_state": None if rows else "no recurring errands supplied"}
