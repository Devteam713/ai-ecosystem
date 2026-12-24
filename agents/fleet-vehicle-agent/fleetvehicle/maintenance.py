"""Maintenance schedule + alerts by date AND mileage.

Next due is the explicit next_due_date/next_due_mileage when supplied,
else last_done + interval. A task is overdue when EITHER dimension is
past due, due_soon when either is inside the window, ok otherwise, and
unavailable when neither dimension can be computed (never guessed).
"""
from __future__ import annotations

from datetime import timedelta

from .ingest import num, parse_date, rows_for, unavailable


def _task_status(task, vehicle, as_of, window_days, window_miles):
    next_date = parse_date(task.get("next_due_date"), "next_due_date")
    if next_date is None:
        last = parse_date(task.get("last_done_date"), "last_done_date")
        interval = num(task.get("interval_days"), "interval_days")
        if last is not None and interval is not None:
            next_date = last + timedelta(days=int(interval))
    next_miles = num(task.get("next_due_mileage"), "next_due_mileage")
    if next_miles is None:
        last_m = num(task.get("last_done_mileage"), "last_done_mileage")
        interval_m = num(task.get("interval_miles"), "interval_miles")
        if last_m is not None and interval_m is not None:
            next_miles = last_m + interval_m
    current = num(vehicle.get("current_mileage"), "current_mileage")

    days_remaining = (next_date - as_of).days if next_date else None
    miles_remaining = (round(next_miles - current, 1)
                       if next_miles is not None and current is not None
                       else None)
    if days_remaining is None and miles_remaining is None:
        status = unavailable(
            "cannot compute due date or mileage: supply next_due_date/"
            "next_due_mileage, or last_done + interval (and the vehicle's "
            "current_mileage for the mileage dimension)")
    elif (days_remaining is not None and days_remaining < 0) or \
            (miles_remaining is not None and miles_remaining < 0):
        status = "overdue"
    elif (days_remaining is not None and days_remaining <= window_days) or \
            (miles_remaining is not None and miles_remaining <= window_miles):
        status = "due_soon"
    else:
        status = "ok"
    return {
        "vehicle_id": task.get("vehicle_id"),
        "task": task.get("task"),
        "last_done_date": task.get("last_done_date"),
        "last_done_mileage": num(task.get("last_done_mileage"),
                                 "last_done_mileage"),
        "next_due_date": next_date.isoformat() if next_date else None,
        "next_due_mileage": next_miles,
        "days_remaining": days_remaining,
        "miles_remaining": miles_remaining,
        "status": status,
    }


def maintenance_schedule(data, as_of, window_days=30, window_miles=500,
                         vehicle_id=None, alerts_only=False):
    by_id = {v["id"]: v for v in data["vehicles"]}
    tasks = [_task_status(t, by_id[t["vehicle_id"]], as_of,
                          window_days, window_miles)
             for t in rows_for(data, "maintenance", vehicle_id)]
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
    return {"window_days": window_days, "window_miles": window_miles,
            "counts": counts, "tasks": tasks}
