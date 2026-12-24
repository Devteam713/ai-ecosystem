"""Event planning register over a JSON file Erik supplies.

Register shape:
  {"events": [{"name","date","venue"?,"capacity"?,
     "budget":   [{"item","category"?,"planned","actual"?,"vendor"?}],
     "guests":   [{"name","status","party_size"?,"contact"?}],
     "tasks":    [{"title","owner"?,"vendor"?,"due","status"}],
     "schedule": [{"time","title","duration_min"?,"owner"?,"notes"?}]}]}
Missing fields are reported unavailable, never invented.
"""
from __future__ import annotations
import json
from pathlib import Path

GUEST_STATUSES = ("invited", "confirmed", "declined", "maybe", "waitlist",
                  "checked_in")
TASK_STATUSES = ("todo", "in_progress", "done", "blocked", "cancelled")


def load_register(path) -> dict:
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict) or not isinstance(data.get("events"), list):
        raise ValueError("register must be a JSON object with an 'events' list")
    return data


def save_register(path, data: dict) -> None:
    Path(path).write_text(json.dumps(data, indent=2) + "\n")


def get_event(data: dict, name: str | None = None) -> dict:
    events = data["events"]
    if not events:
        raise ValueError("register has no events")
    if name is None:
        if len(events) > 1:
            raise ValueError("multiple events in register; name one with --event "
                             f"({', '.join(str(e.get('name')) for e in events)})")
        return events[0]
    for e in events:
        if e.get("name") == name:
            return e
    raise ValueError(f"no event named {name!r}; have: "
                     f"{', '.join(str(e.get('name')) for e in events)}")


def event_index(data: dict) -> dict:
    rows = []
    for e in data["events"]:
        rows.append({"name": e.get("name"), "date": e.get("date"),
                     "venue": e.get("venue"),
                     "capacity": e.get("capacity"),
                     "budget_items": len(e.get("budget") or []),
                     "guests": len(e.get("guests") or []),
                     "tasks": len(e.get("tasks") or []),
                     "schedule_items": len(e.get("schedule") or [])})
    out = {"available": True, "event_count": len(rows), "events": rows}
    if data.get("_label"):
        out["data_label"] = data["_label"]
    return out


def add_event(data: dict, name: str, date: str, venue: str = "",
              capacity: int | None = None) -> dict:
    if not name.strip() or not date.strip():
        raise ValueError("event name and date are required")
    if capacity is not None and capacity <= 0:
        raise ValueError("capacity must be positive")
    if any(e.get("name") == name for e in data["events"]):
        raise ValueError(f"event {name!r} already registered")
    entry = {"name": name, "date": date, "budget": [], "guests": [],
             "tasks": [], "schedule": []}
    if venue:
        entry["venue"] = venue
    if capacity is not None:
        entry["capacity"] = capacity
    data["events"].append(entry)
    return entry
