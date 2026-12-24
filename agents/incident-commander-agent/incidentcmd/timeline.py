"""Timeline builder from supplied events: ordering, duration, gaps, milestones.
Events without a parseable timestamp are listed unplaced, never re-dated."""
from __future__ import annotations
from .ingest import coverage, get, parse_datetime, unavailable

MILESTONES = ["detected", "declared", "mitigated", "resolved"]

def build_timeline(ds, gap_minutes=30):
    data = ds["data"]
    events_in = data.get("events") if isinstance(data.get("events"), list) else []
    placed, unplaced = [], []
    for e in events_in:
        if not isinstance(e, dict):
            continue
        ts = parse_datetime(get(e, "timestamp", "time", "at"))
        entry = {"timestamp": ts.isoformat() if ts else None,
                 "event": get(e, "event", "description", "summary")
                          or unavailable("event text not supplied"),
                 "actor": get(e, "actor", "by") or unavailable("actor not supplied"),
                 "type": (str(get(e, "type")).strip().lower()
                          if get(e, "type") else None)}
        if ts:
            placed.append((ts, entry))
        else:
            unplaced.append(entry)
    placed.sort(key=lambda t: t[0])
    gaps = []
    for (t1, a), (t2, b) in zip(placed, placed[1:]):
        mins = (t2 - t1).total_seconds() / 60
        if mins > gap_minutes:
            gaps.append({"from": a["timestamp"], "to": b["timestamp"],
                         "gap_minutes": round(mins, 1),
                         "note": f"no supplied events for {round(mins, 1):g} minutes "
                                 f"(threshold {gap_minutes:g}); silence is reported, "
                                 "not filled in"})
    duration = (round((placed[-1][0] - placed[0][0]).total_seconds() / 60, 1)
                if len(placed) >= 2 else unavailable(
                    "fewer than two timestamped events supplied"))
    milestone_at = {}
    for ts, e in placed:
        if e["type"] in MILESTONES and e["type"] not in milestone_at:
            milestone_at[e["type"]] = ts
    def _between(a, b):
        if a in milestone_at and b in milestone_at:
            return round((milestone_at[b] - milestone_at[a]).total_seconds() / 60, 1)
        return unavailable(f"{a}/{b} milestone timestamps not both supplied")
    return {
        "coverage": coverage(ds),
        "basis": "supplied events only, sorted by supplied timestamp",
        "events": [e for _, e in placed],
        "unplaced_events": unplaced,
        "event_count": len(placed),
        "duration_minutes_first_to_last": duration,
        "gap_threshold_minutes": gap_minutes,
        "gaps": gaps,
        "milestones": {m: (milestone_at[m].isoformat() if m in milestone_at
                           else unavailable(f"{m} milestone not supplied"))
                       for m in MILESTONES},
        "minutes_detected_to_declared": _between("detected", "declared"),
        "minutes_detected_to_mitigated": _between("detected", "mitigated"),
        "minutes_detected_to_resolved": _between("detected", "resolved"),
    }
