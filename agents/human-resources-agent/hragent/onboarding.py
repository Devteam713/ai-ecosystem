"""Onboarding checklist runs: per-employee completion and overdue tasks."""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from .ingest import parse_date, unavailable


def _done(task):
    return bool(task.get("completed_date")) or task.get("status") in (
        "completed", "complete", "done")


def onboarding(data, as_of: date):
    tasks = data.rows("onboarding_tasks")
    if tasks is None:
        return unavailable("no 'onboarding_tasks' section in the supplied "
                           "data; onboarding state is not inferred from "
                           "hire dates")
    emps = data.employee_map()
    by_emp = defaultdict(list)
    for t in tasks:
        by_emp[t.get("employee_id")].append(t)
    runs, overdue = [], []
    for emp_id, items in sorted(by_emp.items(), key=lambda kv: str(kv[0])):
        done = sum(1 for t in items if _done(t))
        emp_overdue = []
        for t in items:
            due = parse_date(t.get("due_date"))
            if not _done(t) and due and due < as_of:
                entry = {"employee_id": emp_id,
                         "name": (emps.get(emp_id) or {}).get("name"),
                         "task": t.get("task"),
                         "due_date": t.get("due_date"),
                         "days_overdue": (as_of - due).days}
                emp_overdue.append(entry)
                overdue.append(entry)
        runs.append({
            "employee_id": emp_id,
            "name": (emps.get(emp_id) or {}).get("name"),
            "tasks_total": len(items),
            "tasks_completed": done,
            "completion_pct": round(100 * done / len(items), 1) if items else None,
            "complete": done == len(items) and bool(items),
            "overdue_tasks": emp_overdue,
        })
    total = len(tasks)
    done_total = sum(1 for t in tasks if _done(t))
    return {
        "available": True,
        "as_of": as_of.isoformat(),
        "employees_in_onboarding": len(runs),
        "tasks_total": total,
        "tasks_completed": done_total,
        "overall_completion_pct": round(100 * done_total / total, 1)
        if total else None,
        "fully_complete_employees": sum(1 for r in runs if r["complete"]),
        "overdue_count": len(overdue),
        "overdue": sorted(overdue, key=lambda o: -o["days_overdue"]),
        "runs": runs,
    }
