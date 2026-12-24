
"""Timeline from supplied source events. Events as supplied, not verified."""
from __future__ import annotations
from .ingest import get, parse_date, coverage
from .pii import mask_text

FIELDS = {"date": ("date", "event_date"), "event": ("event", "description"),
          "source_id": ("source_id", "source")}

def source_timeline(ds, gap_days=30):
    dated, undated = [], []
    for r in ds["rows"]:
        d = parse_date(get(r, *FIELDS["date"]))
        entry = {"date": d.isoformat() if d else None,
                 "event": mask_text(get(r, *FIELDS["event"])),
                 "source_id": get(r, *FIELDS["source_id"]), "_d": d}
        (dated if d else undated).append(entry)
    dated.sort(key=lambda e: e["_d"])
    gaps, same_date = [], {}
    for e in dated:
        same_date.setdefault(e["date"], []).append(e["event"])
    for prev, cur in zip(dated, dated[1:]):
        delta = (cur["_d"] - prev["_d"]).days
        if delta > gap_days:
            gaps.append({"from": prev["date"], "to": cur["date"], "gap_days": delta})
    for e in dated + undated:
        e.pop("_d")
    return {"coverage": coverage(ds, FIELDS), "events": dated,
            "undated_events_date_unavailable": undated,
            "span": ({"first": dated[0]["date"], "last": dated[-1]["date"]}
                     if dated else None),
            "same_date_groups": {d: evs for d, evs in same_date.items() if len(evs) > 1},
            "gaps_over_threshold": gaps, "gap_threshold_days": gap_days,
            "note": "Events as supplied from the named sources; timeline "
                    "does not verify them against live sources."}
