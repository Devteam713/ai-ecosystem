"""Household inventory (item/room/value/warranty) + warranty register.

Totals: if any item has no value, the grand total is unavailable and the
known subtotal is shown labeled as such - a partial sum is never the total.
"""
from __future__ import annotations

from .ingest import mask, num, parse_date, unavailable


def _status(expires, as_of, window_days):
    if expires is None:
        return unavailable("expiry date not supplied")
    days = (expires - as_of).days
    return ("expired" if days < 0 else
            "expiring_soon" if days <= window_days else "active")


def inventory_summary(data, as_of, window_days=30, room=None):
    items, by_room, known_total, missing_value = [], {}, 0.0, 0
    for it in data.get("inventory") or []:
        if room and (it.get("room") or "") != room:
            continue
        value = num(it.get("value"), "value")
        expires = parse_date(it.get("warranty_expires"), "warranty_expires")
        if value is None:
            missing_value += 1
        else:
            known_total += value
            r = it.get("room") or "unspecified"
            by_room[r] = round(by_room.get(r, 0.0) + value, 2)
        items.append({
            "id": it.get("id"), "name": it["name"],
            "room": it.get("room"), "value": value,
            "purchase_date": it.get("purchase_date"),
            "serial_number_masked": mask(it.get("serial_number")),
            "warranty_expires": expires.isoformat() if expires else None,
            "warranty_status": _status(expires, as_of, window_days)
                if expires else None,
        })
    total = (round(known_total, 2) if missing_value == 0 else unavailable(
        f"{missing_value} item(s) have no value; known subtotal is "
        f"{round(known_total, 2)}"))
    return {"items": items, "item_count": len(items),
            "known_value_subtotal": round(known_total, 2),
            "total_value": total, "value_by_room": by_room,
            "items_missing_value": missing_value}


def warranty_register(data, as_of, window_days=30, alerts_only=False):
    """Explicit warranties + inventory items carrying warranty_expires."""
    entries = []
    for w in data.get("warranties") or []:
        expires = parse_date(w.get("expires"), "expires")
        entries.append({"item": w.get("item"), "provider": w.get("provider"),
                        "coverage": w.get("coverage"),
                        "expires": expires.isoformat() if expires else None,
                        "days_remaining": (expires - as_of).days
                            if expires else None,
                        "status": _status(expires, as_of, window_days),
                        "source": "warranties"})
    for it in data.get("inventory") or []:
        expires = parse_date(it.get("warranty_expires"), "warranty_expires")
        if expires is None:
            continue
        entries.append({"item": it["name"], "provider": None,
                        "coverage": None,
                        "expires": expires.isoformat(),
                        "days_remaining": (expires - as_of).days,
                        "status": _status(expires, as_of, window_days),
                        "source": "inventory"})
    entries.sort(key=lambda e: (e["days_remaining"] is None,
                                e["days_remaining"] or 0))
    counts = {s: sum(1 for e in entries if e["status"] == s)
              for s in ("expired", "expiring_soon", "active")}
    if alerts_only:
        entries = [e for e in entries
                   if e["status"] in ("expired", "expiring_soon")]
    return {"window_days": window_days, "counts": counts,
            "warranties": entries}
