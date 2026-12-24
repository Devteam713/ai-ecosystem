"""IOC lifecycle from supplied dates/status, as of a stated date.

revoked (supplied status) wins over everything. Otherwise an expiry
before as_of is expired; expiry within 30 days is expiring_soon;
no expiry supplied is active_no_expiry_supplied (flagged -- expiry
is unavailable, not assumed infinite). Also flags stale last_seen
(>180 days before as_of), missing dates, and future-dated fields.
Nothing here contacts or validates an indicator.
"""
from __future__ import annotations

from datetime import date, timedelta

from .register import public_row

EXPIRING_SOON_DAYS = 30
STALE_DAYS = 180


def lifecycle(register: list[dict], as_of: date) -> dict:
    rows = []
    counts = {"active": 0, "active_no_expiry_supplied": 0,
              "expiring_soon": 0, "expired": 0, "revoked": 0,
              "inactive_supplied": 0}
    for r in register:
        flags = []
        if r["status_supplied"] == "revoked":
            state = "revoked"
        elif r["expiry"] and r["expiry"] < as_of:
            state = "expired"
        elif r["status_supplied"] in ("expired", "inactive"):
            state = "inactive_supplied"
            flags.append(f"supplied_status_{r['status_supplied']}")
        elif r["expiry"] and r["expiry"] <= as_of + timedelta(
                days=EXPIRING_SOON_DAYS):
            state = "expiring_soon"
        elif r["expiry"]:
            state = "active"
        else:
            state = "active_no_expiry_supplied"
            flags.append("expiry_unavailable_not_assumed_infinite")
        counts[state] += 1
        if r["expiry"] is None and state != "revoked":
            flags.append("no_expiry_supplied")
        if r["last_seen"] is None:
            flags.append("last_seen_unavailable")
        elif r["last_seen"] < as_of - timedelta(days=STALE_DAYS):
            flags.append(f"stale_last_seen_over_{STALE_DAYS}d")
        if r["first_seen"] is None:
            flags.append("first_seen_unavailable")
        for field in ("first_seen", "last_seen"):
            if r[field] and r[field] > as_of:
                flags.append(f"{field}_in_future_vs_as_of")
        if r["first_seen"] and r["last_seen"] and \
                r["last_seen"] < r["first_seen"]:
            flags.append("last_seen_before_first_seen")
        if r["confidence"] is None:
            flags.append("confidence_unavailable")
        rows.append({**public_row(r), "lifecycle": state, "flags": flags})
    return {
        "as_of": as_of.isoformat(),
        "method": "revoked > expired (expiry < as_of) > supplied "
                  "expired/inactive > expiring_soon (<=30d) > active; "
                  "no expiry supplied is flagged, never assumed infinite",
        "counts": counts,
        "indicators": rows,
        "actionable_active": [r for r in rows if r["lifecycle"] in
                              ("active", "expiring_soon",
                               "active_no_expiry_supplied")],
        "excluded_from_action": [r for r in rows if r["lifecycle"] in
                                 ("expired", "revoked", "inactive_supplied")],
    }
