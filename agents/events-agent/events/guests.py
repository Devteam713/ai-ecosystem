"""RSVP / guest list: status counts, confirmed headcount, capacity flags.

Headcount counts party_size (default 1) for confirmed + checked_in guests.
Capacity flags need a capacity on the event; without one they are
unavailable, never guessed.
"""
from __future__ import annotations
from collections import Counter
from .register import GUEST_STATUSES

ATTENDING = ("confirmed", "checked_in")


def add_guest(event: dict, name: str, status: str = "invited",
              party_size: int = 1, contact: str = "") -> dict:
    if not name.strip():
        raise ValueError("guest name is required")
    if status not in GUEST_STATUSES:
        raise ValueError(f"status must be one of {', '.join(GUEST_STATUSES)}")
    if party_size < 1:
        raise ValueError("party_size must be at least 1")
    rows = event.setdefault("guests", [])
    if any(g.get("name") == name for g in rows):
        raise ValueError(f"guest {name!r} already on the list")
    entry = {"name": name, "status": status, "party_size": party_size}
    if contact:
        entry["contact"] = contact
    rows.append(entry)
    return entry


def set_guest_status(event: dict, name: str, status: str) -> dict:
    if status not in GUEST_STATUSES:
        raise ValueError(f"status must be one of {', '.join(GUEST_STATUSES)}")
    for g in event.get("guests") or []:
        if g.get("name") == name:
            g["status"] = status
            return g
    raise ValueError(f"no guest named {name!r} on this event")


def rsvp_summary(event: dict) -> dict:
    rows = event.get("guests")
    if rows is None:
        return {"available": False, "reason": "event has no 'guests' list",
                "event": event.get("name")}
    counts = Counter()
    headcount = Counter()
    unknown = []
    for g in rows:
        status = g.get("status") or "invited"
        if status not in GUEST_STATUSES:
            unknown.append({"name": g.get("name"), "status": status})
            status = "invited"
        counts[status] += 1
        headcount[status] += int(g.get("party_size") or 1)
    attending = sum(headcount[s] for s in ATTENDING)
    maybe = headcount["maybe"]
    capacity = event.get("capacity")
    if capacity is None:
        cap = {"available": False,
               "reason": "no capacity recorded on event; capacity flags unavailable"}
    else:
        cap = {"available": True, "capacity": capacity,
               "seats_remaining": capacity - attending,
               "over_capacity": attending > capacity,
               "at_risk_if_maybes_confirm": attending + maybe > capacity,
               "fill_pct": round(100 * attending / capacity, 2) if capacity else None}
    return {"available": True, "event": event.get("name"),
            "guest_records": len(rows),
            "status_counts": {s: counts.get(s, 0) for s in GUEST_STATUSES},
            "headcount_by_status": {s: headcount.get(s, 0) for s in GUEST_STATUSES},
            "confirmed_headcount": attending,
            "maybe_headcount": maybe,
            "unknown_statuses": unknown,
            "capacity": cap}
