"""Performance review cycle tracking: due/completed/overdue and the
ratings distribution as recorded. No calibration or fairness claims."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

from .ingest import parse_date, parse_number, unavailable


def _completed(r):
    return bool(r.get("completed_date")) or r.get("status") in (
        "completed", "complete", "done")


def reviews(data, as_of: date):
    rows = data.rows("reviews")
    if rows is None:
        return unavailable("no 'reviews' section in the supplied data")
    emps = data.employee_map()
    by_cycle = defaultdict(list)
    for r in rows:
        by_cycle[r.get("cycle") or "unspecified"].append(r)
    cycles = {}
    for cycle, items in sorted(by_cycle.items()):
        done = [r for r in items if _completed(r)]
        overdue = []
        for r in items:
            due = parse_date(r.get("due_date"))
            if not _completed(r) and due and due < as_of:
                overdue.append({
                    "employee_id": r.get("employee_id"),
                    "name": (emps.get(r.get("employee_id")) or {}).get("name"),
                    "due_date": r.get("due_date"),
                    "days_overdue": (as_of - due).days})
        ratings = [r.get("rating") for r in done
                   if r.get("rating") not in (None, "")]
        numeric = [parse_number(x) for x in ratings]
        numeric = [x for x in numeric if x is not None]
        cycles[cycle] = {
            "total": len(items),
            "completed": len(done),
            "completion_pct": round(100 * len(done) / len(items), 1)
            if items else None,
            "overdue_count": len(overdue),
            "overdue": sorted(overdue, key=lambda o: -o["days_overdue"]),
            "ratings_distribution": dict(Counter(
                str(x) for x in ratings).most_common()),
            "ratings_recorded": len(ratings),
            "avg_numeric_rating": round(sum(numeric) / len(numeric), 3)
            if numeric else None,
            "avg_rating_note": "mean of numeric ratings as recorded; "
                               "scale meaning is the source system's"
            if numeric else "no numeric ratings recorded",
        }
    return {"available": True, "as_of": as_of.isoformat(),
            "cycles": cycles}
