"""Maintenance schedule with due alerts + bills/subscriptions tracker.

Bills: next due is the explicit next_due when supplied (a past date is
overdue), else the next occurrence of due_day on/after the as-of date
(clamped to month end, e.g. due_day 31 -> Feb 28). That assumes prior
occurrences were paid - stated in output. Monthly total converts each
frequency to a monthly equivalent; a bill missing amount or a known
frequency makes the total unavailable (known subtotal shown labeled).
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta

from .ingest import HomeError, mask, num, parse_date, unavailable

MONTHLY_FACTOR = {"weekly": 52 / 12, "monthly": 1.0, "quarterly": 1 / 3,
                  "semiannual": 1 / 6, "annual": 1 / 12}


def maintenance_schedule(data, as_of, window_days=30, alerts_only=False):
    tasks = []
    for t in data.get("maintenance") or []:
        next_due = parse_date(t.get("next_due"), "next_due")
        if next_due is None:
            last = parse_date(t.get("last_done"), "last_done")
            interval = num(t.get("interval_days"), "interval_days")
            if last is not None and interval is not None:
                next_due = last + timedelta(days=int(interval))
        if next_due is None:
            status = unavailable("supply next_due, or last_done + "
                                 "interval_days")
            days = None
        else:
            days = (next_due - as_of).days
            status = ("overdue" if days < 0 else
                      "due_soon" if days <= window_days else "ok")
        tasks.append({"task": t.get("task"), "area": t.get("area"),
                      "last_done": t.get("last_done"),
                      "interval_days": num(t.get("interval_days"),
                                           "interval_days"),
                      "next_due": next_due.isoformat() if next_due else None,
                      "days_remaining": days, "status": status})
    order = {"overdue": 0, "due_soon": 1, "ok": 2}
    tasks.sort(key=lambda t: (order.get(t["status"], 3)
                              if isinstance(t["status"], str) else 3,
                              t["days_remaining"]
                              if t["days_remaining"] is not None else 10**9))
    counts = {s: sum(1 for t in tasks if t["status"] == s)
              for s in ("overdue", "due_soon", "ok")}
    counts["unavailable"] = sum(1 for t in tasks
                                if isinstance(t["status"], dict))
    if alerts_only:
        tasks = [t for t in tasks if t["status"] in ("overdue", "due_soon")]
    return {"window_days": window_days, "counts": counts, "tasks": tasks}


def _next_due_day(as_of, due_day):
    for offset in (0, 1):
        year = as_of.year + (as_of.month - 1 + offset) // 12
        month = (as_of.month - 1 + offset) % 12 + 1
        day = min(due_day, calendar.monthrange(year, month)[1])
        candidate = date(year, month, day)
        if candidate >= as_of:
            return candidate
    raise AssertionError("unreachable")  # pragma: no cover


def bills_summary(data, as_of, window_days=14, alerts_only=False):
    bills, known_monthly, incomplete = [], 0.0, []
    for b in data.get("bills") or []:
        amount = num(b.get("amount"), "amount")
        frequency = (b.get("frequency") or "").lower() or None
        if frequency is not None and frequency not in MONTHLY_FACTOR:
            raise HomeError(
                f"bill {b['name']}: unknown frequency {frequency!r} "
                f"(want {'|'.join(MONTHLY_FACTOR)})")
        monthly = (round(amount * MONTHLY_FACTOR[frequency], 2)
                   if amount is not None and frequency else None)
        if monthly is None:
            incomplete.append(b["name"])
        else:
            known_monthly += monthly
        next_due = parse_date(b.get("next_due"), "next_due")
        basis = "explicit next_due"
        if next_due is None and b.get("due_day") is not None:
            next_due = _next_due_day(as_of, b["due_day"])
            basis = "next due_day occurrence (prior ones assumed paid)"
        if next_due is None:
            days, status = None, unavailable(
                "supply next_due or due_day for due alerts")
        else:
            days = (next_due - as_of).days
            status = ("overdue" if days < 0 else
                      "due_soon" if days <= window_days else "ok")
        bills.append({"name": b["name"], "amount": amount,
                      "frequency": frequency,
                      "monthly_equivalent": monthly,
                      "next_due": next_due.isoformat() if next_due else None,
                      "next_due_basis": basis if next_due else None,
                      "days_remaining": days, "status": status,
                      "autopay": bool(b.get("autopay")),
                      "account_number_masked": mask(b.get("account_number"))})
    bills.sort(key=lambda b: (b["days_remaining"] is None,
                              b["days_remaining"] or 0))
    monthly_total = (round(known_monthly, 2) if not incomplete else
                     unavailable(f"bill(s) missing amount/frequency: "
                                 f"{', '.join(incomplete)}; known monthly "
                                 f"subtotal is {round(known_monthly, 2)}"))
    counts = {s: sum(1 for b in bills if b["status"] == s)
              for s in ("overdue", "due_soon", "ok")}
    if alerts_only:
        bills = [b for b in bills if b["status"] in ("overdue", "due_soon")]
    return {"window_days": window_days, "counts": counts, "bills": bills,
            "known_monthly_subtotal": round(known_monthly, 2),
            "monthly_total": monthly_total,
            "annualized_monthly_total": round(monthly_total * 12, 2)
                if isinstance(monthly_total, (int, float)) else
                unavailable("monthly total unavailable")}
