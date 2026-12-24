"""Training / certification expiry alerts from explicit expiry dates."""
from __future__ import annotations

from datetime import date, timedelta

from .ingest import parse_date, unavailable


def training(data, as_of: date, expiring_within_days: int = 60):
    rows = data.rows("training")
    if rows is None:
        return unavailable("no 'training' section in the supplied data")
    emps = data.employee_map()
    horizon = as_of + timedelta(days=expiring_within_days)
    expired, expiring, current, no_expiry = [], [], 0, 0
    for r in rows:
        expiry = parse_date(r.get("expiry_date"))
        entry = {"employee_id": r.get("employee_id"),
                 "name": (emps.get(r.get("employee_id")) or {}).get("name"),
                 "course": r.get("course") or r.get("certification")
                 or r.get("name"),
                 "completed_date": r.get("completed_date"),
                 "expiry_date": r.get("expiry_date")}
        if expiry is None:
            no_expiry += 1
        elif expiry < as_of:
            entry["days_expired"] = (as_of - expiry).days
            expired.append(entry)
        elif expiry <= horizon:
            entry["days_until_expiry"] = (expiry - as_of).days
            expiring.append(entry)
        else:
            current += 1
    return {
        "available": True,
        "as_of": as_of.isoformat(),
        "expiring_within_days": expiring_within_days,
        "records": len(rows),
        "current_beyond_horizon": current,
        "expired_count": len(expired),
        "expired": sorted(expired, key=lambda e: -e["days_expired"]),
        "expiring_soon_count": len(expiring),
        "expiring_soon": sorted(expiring,
                                key=lambda e: e["days_until_expiry"]),
        "no_expiry_date_recorded": no_expiry,
        "note": "records without an expiry_date cannot be alerted on; "
                "validity periods are never assumed",
    }
