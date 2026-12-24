"""Retest scheduling: due dates + overdue flags from supplied run dates.

Due = last run date + interval. Interval is per-case
retest_interval_days, else the operator default (90). A latest outcome of
missed/partial shortens the interval to at most 30 days (fix-and-retest
sooner; stated rule, override by setting a smaller per-case interval is
not needed -- a larger explicit per-case interval still caps at 30 after
a miss/partial). Never-run cases are due now (overdue flag with reason
never_run). Tested cases with no run_date: due date unavailable.
"""
from __future__ import annotations

from datetime import date, timedelta

from .register import latest_results, parse_date

DEFAULT_INTERVAL_DAYS = 90
MISS_RETEST_CAP_DAYS = 30
DUE_SOON_DAYS = 14


def retest_schedule(cases, results, as_of=None,
                    default_interval_days=DEFAULT_INTERVAL_DAYS):
    as_of = as_of or date.today()
    if default_interval_days <= 0:
        raise ValueError("default interval must be a positive number of days")
    latest = latest_results(results)
    rows = []
    for c in cases:
        last = latest.get(c["case_id"])
        interval = c["retest_interval_days"] or default_interval_days
        interval_source = ("case" if c["retest_interval_days"]
                           else "default")
        if last and last["outcome"] in ("missed", "partial") \
                and interval > MISS_RETEST_CAP_DAYS:
            interval = MISS_RETEST_CAP_DAYS
            interval_source += "+miss_partial_cap_30"
        row = {
            "case_id": c["case_id"], "technique_id": c["technique_id"],
            "tactic": c["tactic"],
            "last_outcome": last["outcome"] if last else None,
            "last_run_date": last["run_date"] if last else None,
            "interval_days": interval, "interval_source": interval_source,
            "due_date": None, "status": None, "days_overdue": None,
            "reason": None,
        }
        if last is None:
            row.update(status="overdue", due_date=as_of.isoformat(),
                       days_overdue=0,
                       reason="never_run: no supplied result on file")
        elif not last["run_date"]:
            row.update(status="unavailable",
                       reason="latest result has no run_date; due date "
                              "cannot be computed (not invented)")
        else:
            due = parse_date(last["run_date"]) + timedelta(days=interval)
            row["due_date"] = due.isoformat()
            delta = (as_of - due).days
            if delta > 0:
                row.update(status="overdue", days_overdue=delta)
            elif delta >= -DUE_SOON_DAYS:
                row.update(status="due_soon", days_overdue=0)
            else:
                row.update(status="scheduled", days_overdue=0)
        rows.append(row)
    order = {"overdue": 0, "due_soon": 1, "unavailable": 2, "scheduled": 3}
    rows.sort(key=lambda r: (order[r["status"]], r["due_date"] or "9999",
                             r["case_id"]))
    return {
        "as_of": as_of.isoformat(),
        "default_interval_days": default_interval_days,
        "rule": "due = last run + interval (case interval else default; "
                "missed/partial caps interval at 30d); never-run = due now; "
                "undated result = unavailable",
        "overdue": sum(1 for r in rows if r["status"] == "overdue"),
        "due_soon": sum(1 for r in rows if r["status"] == "due_soon"),
        "scheduled": sum(1 for r in rows if r["status"] == "scheduled"),
        "unavailable": sum(1 for r in rows if r["status"] == "unavailable"),
        "rows": rows,
    }
