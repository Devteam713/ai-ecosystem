"""Vendor/task timeline: due dates, overdue flags vs an explicit 'today'.

'today' is a parameter (CLI --today, default the real current date) so
results are reproducible and tests don't depend on the clock.
"""
from __future__ import annotations
import datetime
from collections import Counter
from .register import TASK_STATUSES

OPEN = ("todo", "in_progress", "blocked")


def _parse_date(value, field="due"):
    try:
        return datetime.date.fromisoformat(str(value))
    except (ValueError, TypeError):
        raise ValueError(f"{field} must be an ISO date YYYY-MM-DD, got {value!r}")


def add_task(event: dict, title: str, due: str, owner: str = "",
             vendor: str = "", status: str = "todo") -> dict:
    if not title.strip():
        raise ValueError("task title is required")
    _parse_date(due)
    if status not in TASK_STATUSES:
        raise ValueError(f"status must be one of {', '.join(TASK_STATUSES)}")
    entry = {"title": title, "due": due, "status": status}
    if owner:
        entry["owner"] = owner
    if vendor:
        entry["vendor"] = vendor
    event.setdefault("tasks", []).append(entry)
    return entry


def timeline(event: dict, today: str | None = None) -> dict:
    rows = event.get("tasks")
    if rows is None:
        return {"available": False, "reason": "event has no 'tasks' list",
                "event": event.get("name")}
    today_d = (_parse_date(today, "today") if today
               else datetime.date.today())
    tasks, errors = [], []
    for r in rows:
        status = r.get("status") or "todo"
        try:
            due = _parse_date(r.get("due"))
        except ValueError as e:
            errors.append({"title": r.get("title"), "error": str(e)})
            continue
        overdue = status in OPEN and due < today_d
        tasks.append({"title": r.get("title"), "owner": r.get("owner"),
                      "vendor": r.get("vendor"), "due": due.isoformat(),
                      "status": status, "overdue": overdue,
                      "days_until_due": (due - today_d).days,
                      "due_today": status in OPEN and due == today_d})
    tasks.sort(key=lambda t: (t["due"], t["title"] or ""))
    counts = Counter(t["status"] for t in tasks)
    vendors = sorted({t["vendor"] for t in tasks if t["vendor"]})
    return {"available": True, "event": event.get("name"),
            "event_date": event.get("date"), "today": today_d.isoformat(),
            "task_count": len(tasks),
            "status_counts": {s: counts.get(s, 0) for s in TASK_STATUSES},
            "overdue": [t for t in tasks if t["overdue"]],
            "overdue_count": sum(1 for t in tasks if t["overdue"]),
            "due_today": [t["title"] for t in tasks if t["due_today"]],
            "vendors": vendors,
            "date_errors": errors,
            "tasks": tasks}
