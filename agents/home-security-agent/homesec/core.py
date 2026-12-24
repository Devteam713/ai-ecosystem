"""Physical security register: locks/cameras/lights/alarm inventory +
status, hardening checklist runs, incident log, maintenance/battery
reminders. NO camera access, NO feeds, NO surveillance of anyone:
statuses are whatever the user recorded after checking in person."""
from __future__ import annotations
from datetime import timedelta
from .ingest import due_status, parse_date, unavailable

__all__ = ["inventory_register", "checklist_register", "incidents_register", "maintenance_register"]

def inventory_register(data, as_of, window_days=30):
    rows = []
    for a in data.get("assets") or []:
        checked = parse_date(a.get("last_checked"), "last_checked")
        rows.append({"name": a["name"], "type": a.get("type") or "other",
                     "location": a.get("location"),
                     "status": a.get("status") or "unknown",
                     "installed": a.get("installed"),
                     "last_checked": checked.isoformat() if checked else None,
                     "days_since_checked": (as_of - checked).days if checked else None,
                     "battery_pct": a.get("battery_pct"),
                     "battery_due": a.get("battery_due"),
                     "next_maintenance": a.get("next_maintenance"),
                     "feed": None, "camera_access": False})
    counts = {k: sum(1 for r in rows if r["status"] == k)
              for k in ("ok", "offline", "needs_attention", "unknown")}
    by_type = {}
    for r in rows: by_type[r["type"]] = by_type.get(r["type"], 0) + 1
    return {"counts_by_status": counts, "counts_by_type": by_type, "assets": rows,
            "note": "inventory + user-recorded status only; no camera feeds are accessed or stored",
            "empty_state": None if rows else "no user-entered security assets"}

def checklist_register(data, as_of):
    runs = []
    for run in data.get("checklist_runs") or []:
        items = run.get("items") or []
        done = sum(1 for it in items if it.get("done"))
        runs.append({"date": run.get("date"), "items_total": len(items), "items_done": done,
                     "score_pct": round(100.0 * done / len(items), 1) if items else None,
                     "open_items": [it["item"] for it in items if not it.get("done")]})
    runs.sort(key=lambda r: r["date"] or "", reverse=True)
    latest = runs[0] if runs else None
    return {"runs": len(runs), "latest": latest, "checklist_runs": runs,
            "score": latest["score_pct"] if latest and latest["score_pct"] is not None
                     else unavailable("no checklist run with items supplied"),
            "empty_state": None if runs else "no user-entered checklist runs"}

def incidents_register(data, as_of):
    rows = [{"date": i["date"], "type": i.get("type"), "description": i.get("description"),
             "resolved": bool(i.get("resolved"))} for i in data.get("incidents") or []]
    rows.sort(key=lambda r: r["date"], reverse=True)
    return {"count": len(rows), "open": sum(1 for r in rows if not r["resolved"]),
            "resolved": sum(1 for r in rows if r["resolved"]), "incidents": rows,
            "note": "user-recorded observations only; this agent does not detect or verify incidents",
            "empty_state": None if rows else "no user-entered incidents/observations"}

def maintenance_register(data, as_of, window_days=30):
    rows = []
    for a in data.get("assets") or []:
        for field, label in (("battery_due", "battery"), ("next_maintenance", "maintenance")):
            d = parse_date(a.get(field), field)
            if d:
                days = (d - as_of).days
                rows.append({"task": f"{a['name']}: {label}", "source": "asset",
                             "next_due": d.isoformat(), "days_until": days,
                             "status": due_status(days, window_days)})
    for m in data.get("maintenance") or []:
        nxt = parse_date(m.get("next_due"), "next_due")
        if nxt is None and m.get("last_done") and m.get("interval_days"):
            nxt = parse_date(m["last_done"], "last_done") + timedelta(days=m["interval_days"])
        days = (nxt - as_of).days if nxt else None
        rows.append({"task": m["task"], "source": "maintenance",
                     "next_due": nxt.isoformat() if nxt else None, "days_until": days,
                     "status": due_status(days, window_days)})
    rows.sort(key=lambda r: (r["next_due"] is None, r["next_due"] or ""))
    counts = {k: sum(1 for r in rows if r["status"] == k)
              for k in ("overdue", "due_soon", "ok", "unavailable")}
    return {"window_days": window_days, "counts": counts, "reminders": rows,
            "empty_state": None if rows else "no maintenance/battery dates supplied"}
