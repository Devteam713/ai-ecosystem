"""Incident response playbook tracker (defensive, own assets only).

Phases, in order: detect -> contain -> eradicate -> recover -> lessons
-> closed. Transitions move exactly one step forward; backward or
skipped transitions are rejected so the timeline stays honest.

Metrics from operator-supplied timestamps:
  MTTD = detected_at - occurred_at          (mean time to detect)
  MTTR = recovered_at - detected_at         (mean time to recover;
         falls back to closed_at, labeled, when recovered_at absent)
Missing timestamps -> the metric is unavailable with a reason, never
estimated.
"""
from __future__ import annotations

from .io_utils import InputError, load_json, parse_ts

PHASES = ["detect", "contain", "eradicate", "recover", "lessons", "closed"]


def create_incident(incident_id, title, occurred_at=None, severity="medium",
                    asset="") -> dict:
    if not str(incident_id).strip() or not str(title).strip():
        raise InputError("incident needs an id and a title")
    return {
        "id": str(incident_id), "title": str(title),
        "severity": str(severity).lower(), "asset": str(asset),
        "phase": "detect",
        "occurred_at": occurred_at, "detected_at": None,
        "recovered_at": None, "closed_at": None,
        "timeline": [],
    }


def add_timeline_entry(incident: dict, timestamp, note, actor="",
                       phase=None) -> dict:
    entry = {"timestamp": parse_ts(timestamp).isoformat(),
             "note": str(note), "actor": str(actor),
             "phase": phase or incident.get("phase", "detect")}
    if entry["phase"] not in PHASES:
        raise InputError(f"unknown phase {entry['phase']!r}; want {PHASES}")
    incident.setdefault("timeline", []).append(entry)
    incident["timeline"].sort(key=lambda e: e["timestamp"])
    return entry


def transition(incident: dict, to_phase: str, timestamp=None,
               note="") -> dict:
    current = incident.get("phase", "detect")
    if current not in PHASES:
        raise InputError(f"incident in unknown phase {current!r}")
    if to_phase not in PHASES:
        raise InputError(f"unknown phase {to_phase!r}; want {PHASES}")
    if PHASES.index(to_phase) != PHASES.index(current) + 1:
        raise InputError(
            f"invalid transition {current} -> {to_phase}: phases advance "
            f"one step at a time ({' -> '.join(PHASES)})")
    incident["phase"] = to_phase
    if timestamp:
        add_timeline_entry(incident, timestamp,
                           note or f"phase -> {to_phase}", phase=to_phase)
        if to_phase == "recover" and not incident.get("recovered_at"):
            incident["recovered_at"] = parse_ts(timestamp).isoformat()
        if to_phase == "closed" and not incident.get("closed_at"):
            incident["closed_at"] = parse_ts(timestamp).isoformat()
    return incident


def _hours(later, earlier):
    return round((parse_ts(later) - parse_ts(earlier)).total_seconds() / 3600, 2)


def incident_metrics(incident: dict) -> dict:
    occurred = incident.get("occurred_at")
    detected = incident.get("detected_at")
    recovered = incident.get("recovered_at")
    closed = incident.get("closed_at")
    timeline = sorted(incident.get("timeline") or [],
                      key=lambda e: parse_ts(e["timestamp"]))
    durations = []
    for prev, cur in zip(timeline, timeline[1:]):
        durations.append({
            "from": prev["timestamp"], "to": cur["timestamp"],
            "hours": _hours(cur["timestamp"], prev["timestamp"]),
            "note": cur.get("note", "")})
    mttd = {"value_hours": _hours(detected, occurred), "available": True} \
        if occurred and detected else {
            "value_hours": None, "available": False,
            "reason": "needs both occurred_at and detected_at"}
    if detected and recovered:
        mttr = {"value_hours": _hours(recovered, detected),
                "available": True, "basis": "detected_at -> recovered_at"}
    elif detected and closed:
        mttr = {"value_hours": _hours(closed, detected),
                "available": True,
                "basis": "detected_at -> closed_at (recovered_at absent)"}
    else:
        mttr = {"value_hours": None, "available": False,
                "reason": "needs detected_at and recovered_at/closed_at"}
    phase_first_seen = {}
    for entry in timeline:
        phase_first_seen.setdefault(entry.get("phase", ""), entry["timestamp"])
    return {
        "id": incident.get("id"), "title": incident.get("title"),
        "severity": incident.get("severity"),
        "asset": incident.get("asset", ""),
        "phase": incident.get("phase", "detect"),
        "phase_index": PHASES.index(incident.get("phase", "detect")),
        "timeline_entries": len(timeline),
        "timeline": timeline,
        "entry_durations": durations,
        "phase_first_seen": phase_first_seen,
        "mttd": mttd, "mttr": mttr,
    }


def summarize_incidents(incidents: list[dict]) -> dict:
    if not incidents:
        raise InputError("no incidents supplied")
    reports = [incident_metrics(i) for i in incidents]
    mttds = [r["mttd"]["value_hours"] for r in reports if r["mttd"]["available"]]
    mttrs = [r["mttr"]["value_hours"] for r in reports if r["mttr"]["available"]]
    from collections import Counter
    return {
        "incident_count": len(reports),
        "by_phase": dict(Counter(r["phase"] for r in reports)),
        "by_severity": dict(Counter(str(r["severity"]) for r in reports)),
        "open": [r["id"] for r in reports if r["phase"] != "closed"],
        "mean_mttd_hours": round(sum(mttds) / len(mttds), 2) if mttds else None,
        "mean_mttr_hours": round(sum(mttrs) / len(mttrs), 2) if mttrs else None,
        "mttd_basis": f"{len(mttds)}/{len(reports)} incidents had both "
                      "occurred_at and detected_at",
        "mttr_basis": f"{len(mttrs)}/{len(reports)} incidents had "
                      "detected_at and recovered_at/closed_at",
        "incidents": reports,
    }


def summarize_from_file(path) -> dict:
    data, synthetic = load_json(path)
    if isinstance(data, dict):
        incidents = data.get("incidents") or [data]
    else:
        incidents = data
    result = summarize_incidents(incidents)
    result["synthetic"] = synthetic
    if synthetic:
        result["data_label"] = "SYNTHETIC SAMPLE DATA - not real incidents"
    return result
