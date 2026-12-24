"""Hourly / weekday / daily traffic patterns (timestamps as logged;
no timezone conversion is applied or claimed)."""
from __future__ import annotations

from collections import Counter

from .metrics import rows_for

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
            "Saturday", "Sunday")


def patterns(ds, exclude_bots: bool = False) -> dict:
    rows = [r for r in rows_for(ds, exclude_bots) if r.get("timestamp")]
    if not rows:
        return {"available": False,
                "reason": "no timestamp column/values; time patterns "
                          "unavailable"}
    by_hour = Counter(r["timestamp"].hour for r in rows)
    by_weekday = Counter(r["timestamp"].weekday() for r in rows)
    by_date = Counter(r["timestamp"].date().isoformat() for r in rows)
    total = len(rows)
    hours = [{"hour": h, "hits": by_hour.get(h, 0),
              "share_pct": round(by_hour.get(h, 0) / total * 100, 2)}
             for h in range(24)]
    peak = max(hours, key=lambda x: x["hits"])
    return {
        "available": True,
        "timezone_note": "hours/weekdays are as logged; the log's timezone "
                         "is whatever the source used, not converted",
        "timestamped_hits": total,
        "by_hour": hours,
        "peak_hour": peak,
        "by_weekday": [{"weekday": WEEKDAYS[d], "hits": by_weekday.get(d, 0),
                        "share_pct": round(by_weekday.get(d, 0) / total * 100, 2)}
                       for d in range(7)],
        "daily": [{"date": d, "hits": by_date[d]} for d in sorted(by_date)],
    }
