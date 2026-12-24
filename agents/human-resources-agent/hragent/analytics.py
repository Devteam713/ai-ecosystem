"""Turnover + headcount analytics from explicit start/end dates.

Turnover (trailing 12 months to as_of) = terminations in window /
average headcount ((headcount at window start + at as_of) / 2), where
headcount on a date = started on/before it and not ended on/before it.
Employees without a start_date are excluded from dated math and counted.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from .directory import is_active
from .ingest import parse_date, unavailable


def _headcount_on(emps, on: date):
    n = 0
    for e in emps:
        start, end = parse_date(e.get("start_date")), parse_date(e.get("end_date"))
        if start and start <= on and (end is None or end > on):
            n += 1
    return n


def _month_ends(as_of: date, months: int):
    out, year, month = [], as_of.year, as_of.month
    for _ in range(months):
        if month == 12:
            nxt = date(year + 1, 1, 1)
        else:
            nxt = date(year, month + 1, 1)
        out.append(min(nxt - timedelta(days=1), as_of)
                   if (year, month) == (as_of.year, as_of.month)
                   else nxt - timedelta(days=1))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return list(reversed(out))


def analytics(data, as_of: date):
    if data.rows("employees") is None:
        return unavailable("no 'employees' section in the supplied data")
    emps = data.employees()
    active = [e for e in emps if is_active(e)]
    dated = [e for e in emps if parse_date(e.get("start_date"))]
    window_start = as_of - timedelta(days=365)
    hires = [e for e in dated
             if window_start < parse_date(e["start_date"]) <= as_of]
    terms = [e for e in emps if parse_date(e.get("end_date"))
             and window_start < parse_date(e["end_date"]) <= as_of]
    hc_now = _headcount_on(emps, as_of)
    hc_start = _headcount_on(emps, window_start)
    avg_hc = (hc_now + hc_start) / 2
    if dated and avg_hc > 0:
        turnover = {"available": True,
                    "value_pct": round(100 * len(terms) / avg_hc, 2),
                    "terminations_trailing_12m": len(terms),
                    "avg_headcount": avg_hc,
                    "method": "terminations in trailing 365 days / "
                              "((headcount 365d ago + headcount now)/2)"}
    else:
        turnover = unavailable(
            "needs start_date/end_date history; dated employees: "
            f"{len(dated)}, average headcount: {avg_hc}")
    tenures = [(as_of - parse_date(e["start_date"])).days / 365.25
               for e in active if parse_date(e.get("start_date"))]
    trend = [{"month": d.strftime("%Y-%m"),
              "headcount": _headcount_on(emps, d)}
             for d in _month_ends(as_of, 12)] if dated else None
    return {
        "available": True,
        "as_of": as_of.isoformat(),
        "headcount_active": len(active),
        "headcount_by_department": dict(Counter(
            e.get("department") or "unknown" for e in active).most_common()),
        "headcount_by_location": dict(Counter(
            e.get("location") or "unknown" for e in active).most_common()),
        "terminated_total_recorded": len(emps) - len(active),
        "hires_trailing_12m": len(hires) if dated else None,
        "terminations_trailing_12m": len(terms),
        "turnover_trailing_12m": turnover,
        "avg_tenure_years_active": round(sum(tenures) / len(tenures), 2)
        if tenures else None,
        "employees_missing_start_date": len(emps) - len(dated),
        "headcount_trend_12m": trend if trend is not None else unavailable(
            "no start_date values; trend cannot be reconstructed"),
        "note": "headcount trend is reconstructed from recorded "
                "start/end dates only; unrecorded departures are invisible",
    }
