"""IR case management: phases, severity, timeline, comms, MTTD/MTTR.

Phases advance exactly one step: detect -> contain -> eradicate ->
recover -> lessons -> closed. Backward/skipped transitions are rejected
so the timeline stays honest. Metrics come only from operator-supplied
timestamps; missing timestamps make a metric unavailable with a reason,
never estimated.

    MTTD = detected_at  - occurred_at   (mean time to detect)
    MTTC = contained_at - detected_at   (mean time to contain)
    MTTR = recovered_at - detected_at   (mean time to recover; falls back
           to closed_at, labeled, when recovered_at is absent)
"""
from __future__ import annotations

import statistics
from collections import Counter

from .checklist import latest_run_summary
from .evidence import verify_chain
from .io_utils import InputError, norm_ts, parse_ts, reject_secrets

PHASES = ["detect", "contain", "eradicate", "recover", "lessons", "closed"]
SEVERITIES = ["low", "medium", "high", "critical"]
_PHASE_TS = {"contain": "contained_at", "eradicate": "eradicated_at",
             "recover": "recovered_at", "closed": "closed_at"}


def create_case(case_id, title, severity="medium", asset="", owner="",
                occurred_at=None, detected_at=None) -> dict:
    if not str(case_id).strip() or not str(title).strip():
        raise InputError("case needs an id and a title")
    severity = str(severity).lower()
    if severity not in SEVERITIES:
        raise InputError(f"severity must be one of {SEVERITIES}")
    reject_secrets(title)
    return {
        "id": str(case_id), "title": str(title), "severity": severity,
        "asset": str(asset), "owner": str(owner), "phase": "detect",
        "occurred_at": norm_ts(occurred_at),
        "detected_at": norm_ts(detected_at),
        "contained_at": None, "eradicated_at": None,
        "recovered_at": None, "closed_at": None,
        "timeline": [], "evidence": [], "containment_runs": [],
        "comms": [], "review": None,
    }


def get_case(store: dict, case_id: str) -> dict:
    for case in store.get("cases", []):
        if case.get("id") == case_id:
            return case
    ids = [c.get("id") for c in store.get("cases", [])]
    raise InputError(f"no case {case_id!r}; cases in file: {ids or 'none'}")


def add_case(store: dict, case: dict) -> dict:
    if any(c.get("id") == case["id"] for c in store.get("cases", [])):
        raise InputError(f"duplicate case id {case['id']!r}")
    store.setdefault("cases", []).append(case)
    return case


def add_timeline_entry(case: dict, timestamp, note, actor="",
                       phase=None) -> dict:
    reject_secrets(note)
    if not str(note).strip():
        raise InputError("timeline entry needs a note")
    entry = {"timestamp": parse_ts(timestamp).isoformat(),
             "note": str(note), "actor": str(actor),
             "phase": phase or case.get("phase", "detect")}
    if entry["phase"] not in PHASES:
        raise InputError(f"unknown phase {entry['phase']!r}; want {PHASES}")
    case.setdefault("timeline", []).append(entry)
    case["timeline"].sort(key=lambda e: e["timestamp"])
    return entry


def transition(case: dict, to_phase: str, timestamp=None, actor="",
               note="") -> dict:
    current = case.get("phase", "detect")
    if current not in PHASES:
        raise InputError(f"case in unknown phase {current!r}")
    if to_phase not in PHASES:
        raise InputError(f"unknown phase {to_phase!r}; want {PHASES}")
    if PHASES.index(to_phase) != PHASES.index(current) + 1:
        raise InputError(
            f"invalid transition {current} -> {to_phase}: phases advance "
            f"one step at a time ({' -> '.join(PHASES)})")
    case["phase"] = to_phase
    if timestamp:
        ts = parse_ts(timestamp).isoformat()
        field = _PHASE_TS.get(to_phase)
        if field and not case.get(field):
            case[field] = ts
        add_timeline_entry(case, ts, note or f"phase -> {to_phase}",
                           actor=actor, phase=to_phase)
    return case


def add_comms(case: dict, channel, audience, summary, sender="",
              at=None) -> dict:
    """Append to the comms log. Records communication; sends nothing."""
    reject_secrets(summary)
    if not str(channel).strip() or not str(summary).strip():
        raise InputError("comms entry needs a channel and a summary")
    entry = {"at": norm_ts(at), "channel": str(channel),
             "audience": str(audience), "sender": str(sender),
             "summary": str(summary)}
    case.setdefault("comms", []).append(entry)
    case["comms"].sort(key=lambda e: e["at"] or "")
    return entry


def _metric(later, earlier, basis, missing_reason) -> dict:
    if not later or not earlier:
        return {"value_hours": None, "available": False,
                "reason": missing_reason}
    hours = (parse_ts(later) - parse_ts(earlier)).total_seconds() / 3600
    if hours < 0:
        return {"value_hours": None, "available": False,
                "reason": f"negative duration ({basis}): timestamps are "
                          "inconsistent, fix the record"}
    return {"value_hours": round(hours, 2), "available": True,
            "basis": basis}


def case_metrics(case: dict) -> dict:
    mttd = _metric(case.get("detected_at"), case.get("occurred_at"),
                   "occurred_at -> detected_at",
                   "needs both occurred_at and detected_at")
    mttc = _metric(case.get("contained_at"), case.get("detected_at"),
                   "detected_at -> contained_at",
                   "needs both detected_at and contained_at")
    if case.get("recovered_at"):
        mttr = _metric(case["recovered_at"], case.get("detected_at"),
                       "detected_at -> recovered_at",
                       "needs detected_at and recovered_at")
    elif case.get("closed_at"):
        mttr = _metric(case["closed_at"], case.get("detected_at"),
                       "detected_at -> closed_at (recovered_at absent)",
                       "needs detected_at and recovered_at/closed_at")
    else:
        mttr = {"value_hours": None, "available": False,
                "reason": "needs detected_at and recovered_at/closed_at"}
    timeline = sorted(case.get("timeline") or [],
                      key=lambda e: e["timestamp"])
    phase_first_seen = {}
    for entry in timeline:
        phase_first_seen.setdefault(entry.get("phase", ""),
                                    entry["timestamp"])
    return {"mttd": mttd, "mttc": mttc, "mttr": mttr,
            "timeline_entries": len(timeline),
            "phase_first_seen": phase_first_seen}


def case_summary(case: dict) -> dict:
    return {
        "id": case.get("id"), "title": case.get("title"),
        "severity": case.get("severity"), "asset": case.get("asset", ""),
        "owner": case.get("owner", ""), "phase": case.get("phase"),
        "occurred_at": case.get("occurred_at"),
        "detected_at": case.get("detected_at"),
        "contained_at": case.get("contained_at"),
        "eradicated_at": case.get("eradicated_at"),
        "recovered_at": case.get("recovered_at"),
        "closed_at": case.get("closed_at"),
        "metrics": case_metrics(case),
        "timeline": sorted(case.get("timeline") or [],
                           key=lambda e: e["timestamp"]),
        "evidence": {"entries": len(case.get("evidence") or []),
                     "verification": verify_chain(case)},
        "containment": latest_run_summary(case),
        "comms_entries": len(case.get("comms") or []),
        "comms": case.get("comms") or [],
        "review_recorded": bool(case.get("review")),
    }


def aggregate_metrics(cases: list[dict]) -> dict:
    if not cases:
        return {"available": False, "reason": "no cases in file",
                "case_count": 0}
    per_case = [{"id": c.get("id"), "severity": c.get("severity"),
                 "phase": c.get("phase"), **case_metrics(c)}
                for c in cases]
    out = {
        "available": True, "case_count": len(cases),
        "by_phase": dict(Counter(c.get("phase") for c in cases)),
        "by_severity": dict(Counter(str(c.get("severity"))
                                    for c in cases)),
        "open": [c.get("id") for c in cases
                 if c.get("phase") != "closed"],
        "cases": per_case,
    }
    for name in ("mttd", "mttc", "mttr"):
        values = [c[name]["value_hours"] for c in per_case
                  if c[name]["available"]]
        out[f"mean_{name}_hours"] = (round(statistics.mean(values), 2)
                                     if values else None)
        out[f"median_{name}_hours"] = (round(statistics.median(values), 2)
                                       if values else None)
        out[f"{name}_basis"] = (f"{len(values)}/{len(cases)} cases had "
                                "the timestamps this metric needs"
                                if values else
                                "unavailable: no case had the timestamps "
                                "this metric needs")
    return out
