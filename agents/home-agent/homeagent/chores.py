"""Chore rotation scheduler + completion log summary.

Rotation: chore i, occurrence k is assigned to
people[(i + k) % len(people)], so consecutive occurrences rotate and
different chores start on different people. Occurrences fall every
interval_days from start + start_offset_days (default offset = chore
index, staggering same-interval chores). No people or no interval means
that schedule is unavailable - assignments are never invented.
"""
from __future__ import annotations

from datetime import timedelta

from .ingest import HomeError, num, parse_date, unavailable


def chore_schedule(data, start, days=14):
    if days <= 0:
        raise HomeError("--days must be positive")
    people = [str(p) for p in (data.get("people") or [])]
    if not people:
        return {"schedule": unavailable("no people supplied to rotate "
                                        "chores among"),
                "assignments": []}
    assignments, skipped = [], []
    for i, chore in enumerate(data.get("chores") or []):
        interval = num(chore.get("interval_days"), "interval_days")
        if not interval or interval < 1:
            skipped.append({"chore": chore.get("name"),
                            "reason": "interval_days missing or < 1"})
            continue
        offset = chore.get("start_offset_days")
        offset = i if offset is None else int(offset)
        k = 0
        while True:
            when = start + timedelta(days=offset + k * int(interval))
            if when >= start + timedelta(days=days):
                break
            if when >= start:
                assignments.append({
                    "date": when.isoformat(), "chore": chore.get("name"),
                    "assigned_to": people[(i + k) % len(people)],
                    "occurrence": k})
            k += 1
    assignments.sort(key=lambda a: (a["date"], a["chore"] or ""))
    per_person = {p: sum(1 for a in assignments if a["assigned_to"] == p)
                  for p in people}
    return {"start": start.isoformat(), "days": days, "people": people,
            "assignments": assignments, "assignments_per_person": per_person,
            "skipped_chores": skipped}


def completion_summary(data):
    log = data.get("chore_log") or []
    if not log:
        return {"completion": unavailable("no chore_log entries supplied")}
    per_person, per_chore, done_total = {}, {}, 0
    for e in log:
        parse_date(e.get("date"), "date")
        done = bool(e.get("done"))
        done_total += done
        for bucket, key in ((per_person, e.get("person") or "unspecified"),
                            (per_chore, e.get("chore") or "unspecified")):
            b = bucket.setdefault(key, {"logged": 0, "done": 0})
            b["logged"] += 1
            b["done"] += done
    for bucket in (per_person, per_chore):
        for b in bucket.values():
            b["completion_rate_pct"] = round(100 * b["done"] / b["logged"], 1)
    return {"logged": len(log), "done": done_total,
            "completion_rate_pct": round(100 * done_total / len(log), 1),
            "per_person": per_person, "per_chore": per_chore,
            "note": "rate is over logged entries only; unlogged chores "
                    "are not counted either way"}
