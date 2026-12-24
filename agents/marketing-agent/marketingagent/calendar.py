"""Content calendar: report on a supplied calendar + draft slot planner.

Report (from a CSV/JSON with date + title, optional channel/status/owner/
campaign): items sorted by date, status counts, per-channel cadence,
upcoming vs overdue relative to a stated reference date, and the longest
gap with nothing scheduled inside the calendar's own date range.
"Overdue" = date before the reference date and status not in
published/done/posted/live (missing status counts as not published, and
the output says so).

Planner: generates empty dated slots (title left blank for the user to
fill) on chosen weekdays per channel. It invents no topics or copy.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta

from .ingest import Dataset

DONE_STATUSES = {"published", "done", "posted", "live", "complete",
                 "completed", "sent"}
WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5,
            "sun": 6}


def calendar_report(ds: Dataset, today: date | None = None) -> dict:
    missing = [f for f in ("date", "title") if not ds.has(f)]
    if missing:
        return {"available": False,
                "reason": "content calendar needs date and title fields; "
                          "missing: " + ", ".join(missing)}
    ref = today or date.today()
    items = []
    for r in ds.rows:
        if r.get("date") is None or r.get("title") is None:
            continue
        items.append({
            "date": r["date"].isoformat(),
            "title": r["title"],
            "channel": r.get("channel"),
            "status": r.get("status"),
            "owner": r.get("owner"),
            "campaign": r.get("campaign"),
        })
    items.sort(key=lambda x: (x["date"], x["title"]))
    if not items:
        return {"available": False, "reason": "no dated, titled items"}

    status_counts = Counter((i["status"] or "(no status)").lower()
                            for i in items)
    channel_counts = Counter(i["channel"] or "(no channel)" for i in items)
    dates = sorted(date.fromisoformat(i["date"]) for i in items)
    span_days = (dates[-1] - dates[0]).days + 1
    span_weeks = span_days / 7
    cadence = {ch: {"items": n,
                    "items_per_week": round(n / span_weeks, 2)}
               for ch, n in sorted(channel_counts.items())}

    def is_done(i):
        return (i["status"] or "").lower() in DONE_STATUSES

    upcoming = [i for i in items
                if date.fromisoformat(i["date"]) >= ref and not is_done(i)]
    overdue = [i for i in items
               if date.fromisoformat(i["date"]) < ref and not is_done(i)]

    # Longest run of days with nothing scheduled, inside the date range.
    scheduled = set(dates)
    longest = {"days": 0, "start": None, "end": None}
    run_start = None
    d = dates[0]
    while d <= dates[-1]:
        if d not in scheduled:
            run_start = run_start or d
            run_len = (d - run_start).days + 1
            if run_len > longest["days"]:
                longest = {"days": run_len,
                           "start": run_start.isoformat(),
                           "end": d.isoformat()}
        else:
            run_start = None
        d += timedelta(days=1)

    return {
        "available": True,
        "reference_date": ref.isoformat(),
        "coverage": ds.coverage(),
        "items_total": len(items),
        "date_range": {"min": dates[0].isoformat(),
                       "max": dates[-1].isoformat(),
                       "span_days": span_days},
        "status_counts": dict(sorted(status_counts.items())),
        "cadence_by_channel": cadence,
        "overall_items_per_week": round(len(items) / span_weeks, 2),
        "upcoming_count": len(upcoming),
        "upcoming": upcoming[:50],
        "overdue_count": len(overdue),
        "overdue": overdue[:50],
        "overdue_definition": "date before reference date and status not "
                              "in published/done/posted/live; missing "
                              "status counts as not published",
        "longest_gap_no_content": longest,
        "items": items,
    }


def plan_calendar(start: date, weeks: int, channels: list[str],
                  weekdays: list[str]) -> dict:
    """Draft empty slots: one per channel per chosen weekday per week."""
    if weeks <= 0:
        raise ValueError("weeks must be positive")
    if not channels:
        raise ValueError("at least one channel is required")
    bad = [w for w in weekdays if w.lower()[:3] not in WEEKDAYS]
    if bad or not weekdays:
        raise ValueError("weekdays must be chosen from mon,tue,wed,thu,"
                         f"fri,sat,sun; bad: {bad}")
    wanted = sorted({WEEKDAYS[w.lower()[:3]] for w in weekdays})
    # Start at the Monday of the week containing `start`.
    monday = start - timedelta(days=start.weekday())
    slots = []
    for week in range(weeks):
        for wd in wanted:
            d = monday + timedelta(days=week * 7 + wd)
            if d < start:
                continue
            for ch in channels:
                slots.append({"date": d.isoformat(),
                              "weekday": d.strftime("%a").lower(),
                              "channel": ch, "title": "",
                              "status": "planned", "owner": ""})
    slots.sort(key=lambda x: (x["date"], x["channel"]))
    return {
        "draft": True,
        "note": "Empty planning slots only -- titles/owners are yours to "
                "fill; nothing here is scheduled or published anywhere.",
        "start": start.isoformat(), "weeks": weeks,
        "channels": channels,
        "weekdays": [w.lower()[:3] for w in weekdays],
        "slots": slots,
        "slot_count": len(slots),
    }
