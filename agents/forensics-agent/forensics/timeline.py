"""Timeline builder from supplied events (JSON/CSV): sorted,
timezone-aware, with gap flags. Events are operator-supplied records;
nothing is collected from any system. Naive timestamps are flagged
timezone-unavailable and kept out of gap analysis -- never silently
assumed UTC. IOCs defanged; secret-shaped text redacted.
"""
from __future__ import annotations
import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from .safety import sanitize_text

TIMESTAMP_ALIASES = ("timestamp", "time", "@timestamp", "ts", "datetime",
                     "date", "event_time", "collected_at")
EVENT_ALIASES = ("event", "description", "message", "action", "name",
                 "detail")


def parse_events(text: str, fmt: str):
    synthetic = "synthetic" in text[:2000].lower()
    errors = []
    if fmt == "json":
        data = json.loads(text)
        if isinstance(data, dict):
            synthetic = synthetic or bool(data.get("synthetic"))
            for key in ("events", "timeline", "records", "data"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                data = [data]
        if not isinstance(data, list):
            raise ValueError("JSON events file must be a list of objects "
                             "or an object with an events list")
        raw = data
    elif fmt == "csv":
        lines = [ln for ln in text.splitlines()
                 if not ln.lstrip().startswith("#")]
        raw = list(csv.DictReader(io.StringIO("\n".join(lines))))
    else:
        raise ValueError(f"unsupported events format {fmt!r} (json|csv)")
    events = []
    for i, rec in enumerate(raw, 1):
        if not isinstance(rec, dict):
            errors.append({"row": i, "error": "record is not an object"})
            continue
        events.append({str(k).strip().lower(): v for k, v in rec.items()})
    return events, {"synthetic": synthetic, "records": len(events),
                    "parse_errors": errors}


def load_events(path: str):
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"events file not found: {path}")
    fmt = {".json": "json", ".csv": "csv"}.get(p.suffix.lower())
    if fmt is None:
        raise ValueError(f"unsupported events file extension "
                         f"{p.suffix!r} (use .json or .csv)")
    return parse_events(p.read_text(encoding="utf-8", errors="replace"),
                        fmt)


def _first(rec: dict, aliases):
    for a in aliases:
        v = rec.get(a)
        if v is not None and str(v).strip() != "":
            return v
    return None


def build_timeline(events, gap_hours=24.0) -> dict:
    if gap_hours <= 0:
        raise ValueError("gap_hours must be > 0")
    aware, naive, invalid = [], [], []
    for rec in events:
        raw_ts = _first(rec, TIMESTAMP_ALIASES)
        entry = {
            "event": sanitize_text(_first(rec, EVENT_ALIASES)),
            "source": sanitize_text(rec.get("source")),
            "host": sanitize_text(rec.get("host")
                                  or rec.get("source_host")),
            "artifact_id": rec.get("artifact_id"),
            "timestamp_supplied": (str(raw_ts) if raw_ts is not None
                                   else None),
        }
        if raw_ts is None:
            invalid.append({**entry, "problem": "timestamp unavailable"})
            continue
        try:
            dt = datetime.fromisoformat(
                str(raw_ts).strip().replace("Z", "+00:00")
                .replace("z", "+00:00"))
        except ValueError:
            invalid.append({**entry, "problem": "timestamp unparseable"})
            continue
        if dt.tzinfo is None:
            naive.append({**entry,
                          "timestamp": dt.isoformat(),
                          "timezone": "unavailable (naive timestamp; not "
                                      "assumed UTC, excluded from gap "
                                      "analysis)"})
        else:
            aware.append({**entry, "_dt": dt.astimezone(timezone.utc)})
    aware.sort(key=lambda e: e["_dt"])
    timeline, gaps = [], []
    prev = None
    for entry in aware:
        dt = entry.pop("_dt")
        gap = None
        if prev is not None:
            delta_h = (dt - prev).total_seconds() / 3600
            if delta_h > gap_hours:
                gap = round(delta_h, 2)
                gaps.append({"after": prev.isoformat(),
                             "before": dt.isoformat(),
                             "gap_hours": gap})
        timeline.append({**entry, "timestamp_utc": dt.isoformat(),
                         "gap_before_hours": gap})
        prev = dt
    span = None
    if len(timeline) >= 2:
        first = datetime.fromisoformat(timeline[0]["timestamp_utc"])
        last = datetime.fromisoformat(timeline[-1]["timestamp_utc"])
        span = round((last - first).total_seconds() / 3600, 2)
    return {
        "events_total": len(events),
        "events_timeline": len(timeline),
        "span_hours": span,  # None = unavailable (<2 aware events)
        "gap_threshold_hours": gap_hours,
        "gaps": gaps,
        "timeline": timeline,
        "timezone_unavailable_events": naive,
        "invalid_events": invalid,
        "limits": ("Ordering/gaps are only as trustworthy as the supplied "
                   "timestamps and their clocks; a gap means no supplied "
                   "events, not proof nothing happened."),
    }
