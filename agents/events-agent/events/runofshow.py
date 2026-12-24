"""Run-of-show builder: ordered schedule, overlap/gap flags, MD/JSON export.

Times are HH:MM (24h) on the event day. An item without duration_min gets
no computed end time (unavailable) and takes no part in overlap checks.
"""
from __future__ import annotations
import re

_TIME = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def _minutes(value) -> int:
    m = _TIME.match(str(value or ""))
    if not m:
        raise ValueError(f"time must be HH:MM (24h), got {value!r}")
    return int(m.group(1)) * 60 + int(m.group(2))


def _hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def add_schedule_item(event: dict, time: str, title: str,
                      duration_min: int | None = None, owner: str = "",
                      notes: str = "") -> dict:
    _minutes(time)
    if not title.strip():
        raise ValueError("schedule item title is required")
    if duration_min is not None and duration_min <= 0:
        raise ValueError("duration_min must be positive")
    entry = {"time": time, "title": title}
    if duration_min is not None:
        entry["duration_min"] = duration_min
    if owner:
        entry["owner"] = owner
    if notes:
        entry["notes"] = notes
    event.setdefault("schedule", []).append(entry)
    return entry


def run_of_show(event: dict) -> dict:
    rows = event.get("schedule")
    if rows is None:
        return {"available": False, "reason": "event has no 'schedule' list",
                "event": event.get("name")}
    items, errors = [], []
    for r in rows:
        try:
            start = _minutes(r.get("time"))
        except ValueError as e:
            errors.append({"title": r.get("title"), "error": str(e)})
            continue
        dur = r.get("duration_min")
        items.append({"time": _hhmm(start), "title": r.get("title"),
                      "duration_min": dur,
                      "end_time": _hhmm(start + dur) if dur else None,
                      "owner": r.get("owner"), "notes": r.get("notes"),
                      "_start": start, "_end": start + dur if dur else None})
    items.sort(key=lambda i: i["_start"])
    flags = []
    for prev, nxt in zip(items, items[1:]):
        if prev["_end"] is None:
            flags.append({"type": "unknown_duration", "item": prev["title"],
                          "note": "no duration_min; gap/overlap to next item unavailable"})
        elif nxt["_start"] < prev["_end"]:
            flags.append({"type": "overlap", "item": prev["title"],
                          "next": nxt["title"],
                          "overlap_min": prev["_end"] - nxt["_start"]})
        elif nxt["_start"] > prev["_end"]:
            flags.append({"type": "gap", "item": prev["title"],
                          "next": nxt["title"],
                          "gap_min": nxt["_start"] - prev["_end"]})
    for i in items:
        del i["_start"], i["_end"]
    return {"available": True, "event": event.get("name"),
            "date": event.get("date"), "venue": event.get("venue"),
            "item_count": len(items), "items": items,
            "flags": flags, "time_errors": errors}


def run_of_show_markdown(event: dict) -> str:
    ros = run_of_show(event)
    if not ros["available"]:
        raise ValueError(ros["reason"])
    lines = [f"# Run of show — {ros['event'] or 'unnamed event'}", ""]
    meta = " · ".join(str(x) for x in (ros["date"], ros["venue"]) if x)
    if meta:
        lines += [meta, ""]
    lines += ["| Time | End | Item | Owner | Notes |",
              "|---|---|---|---|---|"]
    for i in ros["items"]:
        lines.append("| {time} | {end} | {title} | {owner} | {notes} |".format(
            time=i["time"], end=i["end_time"] or "—", title=i["title"] or "",
            owner=i["owner"] or "", notes=i["notes"] or ""))
    if ros["flags"]:
        lines += ["", "## Flags", ""]
        for f in ros["flags"]:
            detail = f.get("note") or f"{f.get('overlap_min') or f.get('gap_min')} min vs {f.get('next')}"
            lines.append(f"- **{f['type']}**: {f['item']} — {detail}")
    return "\n".join(lines) + "\n"
