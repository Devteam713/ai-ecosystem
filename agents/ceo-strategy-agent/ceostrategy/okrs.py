"""OKR / goal tracking: progress per key result, objective roll-up, and
at-risk flags from elapsed time vs progress. Missing current/target/
baseline/dates yield unavailable with a reason, never an invented value."""
from __future__ import annotations

from datetime import date

AT_RISK_GAP_PCT = 10.0  # progress >10pts behind elapsed time => at risk


def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _num(value):
    return float(value) if isinstance(value, (int, float)) \
        and not isinstance(value, bool) else None


def kr_progress(kr: dict) -> dict:
    current, target = _num(kr.get("current")), _num(kr.get("target"))
    baseline = _num(kr.get("baseline"))
    direction = kr.get("direction", "higher")
    out = {"id": kr.get("id"), "title": kr.get("title"),
           "unit": kr.get("unit"), "current": current, "target": target,
           "baseline": baseline, "direction": direction}
    if current is None or target is None:
        missing = [n for n, v in (("current", current), ("target", target))
                   if v is None]
        return {**out, "progress_pct": None, "available": False,
                "reason": f"missing {', '.join(missing)}"}
    if direction not in ("higher", "lower"):
        return {**out, "progress_pct": None, "available": False,
                "reason": f"unknown direction {direction!r} "
                          "(expected higher|lower)"}
    if direction == "lower" and baseline is None:
        return {**out, "progress_pct": None, "available": False,
                "reason": "direction=lower needs a baseline to measure "
                          "progress from"}
    base = baseline if baseline is not None else 0.0
    if target == base:
        return {**out, "progress_pct": None, "available": False,
                "reason": "target equals baseline; progress undefined"}
    raw = (current - base) / (target - base) * 100.0
    return {**out, "progress_pct": round(max(0.0, min(100.0, raw)), 2),
            "raw_progress_pct": round(raw, 2), "available": True,
            "complete": raw >= 100.0}


def objective_status(obj: dict, as_of: date | None) -> dict:
    krs = [kr_progress(k) for k in obj.get("key_results") or []]
    avail = [k["progress_pct"] for k in krs if k["available"]]
    progress = round(sum(avail) / len(avail), 2) if avail else None
    start, due = _parse_date(obj.get("start_date")), \
        _parse_date(obj.get("due_date"))
    elapsed = None
    if start and due and as_of and due > start:
        elapsed = round(max(0.0, min(100.0,
                        (as_of - start).days / (due - start).days * 100)), 2)
    flags = []
    if progress is None:
        status = "unavailable"
        flags.append("no key result has computable progress")
    elif len(avail) < len(krs):
        status = "incomplete_data"
        flags.append(f"{len(krs) - len(avail)} of {len(krs)} key results "
                     "unavailable; roll-up covers available ones only")
    elif progress >= 100.0:
        status = "complete"
    elif due and as_of and as_of > due:
        status = "overdue"
        flags.append(f"past due date {due.isoformat()} at {progress}%")
    elif elapsed is not None and progress < elapsed - AT_RISK_GAP_PCT:
        status = "at_risk"
        flags.append(f"progress {progress}% is more than "
                     f"{AT_RISK_GAP_PCT:.0f}pts behind elapsed time "
                     f"{elapsed}%")
    elif elapsed is None:
        status = "unknown_time"
        flags.append("start_date/due_date/as_of missing or invalid; "
                     "at-risk vs time unavailable")
    else:
        status = "on_track"
    # Incomplete data can still also be at risk on the available KRs.
    if status == "incomplete_data" and progress is not None \
            and elapsed is not None \
            and progress < elapsed - AT_RISK_GAP_PCT:
        flags.append(f"also at risk: progress {progress}% vs elapsed "
                     f"{elapsed}%")
    return {"id": obj.get("id"), "title": obj.get("title"),
            "owner": obj.get("owner"), "period": obj.get("period"),
            "start_date": obj.get("start_date"),
            "due_date": obj.get("due_date"),
            "progress_pct": progress, "elapsed_pct": elapsed,
            "status": status, "flags": flags, "key_results": krs,
            "key_results_available": len(avail),
            "key_results_total": len(krs)}


def okr_report(store: dict, as_of: str | None = None) -> dict:
    meta = store.get("meta") or {}
    as_of_date = _parse_date(as_of or meta.get("as_of"))
    objectives = [objective_status(o, as_of_date)
                  for o in store.get("okrs") or []]
    if not objectives:
        return {"available": False,
                "reason": "no OKRs supplied in store",
                "objectives": []}
    by_status: dict[str, int] = {}
    for o in objectives:
        by_status[o["status"]] = by_status.get(o["status"], 0) + 1
    progresses = [o["progress_pct"] for o in objectives
                  if o["progress_pct"] is not None]
    return {
        "available": True,
        "as_of": as_of_date.isoformat() if as_of_date else None,
        "as_of_reason": None if as_of_date else
        "no as_of supplied (--as-of or meta.as_of); time-based flags "
        "unavailable",
        "objective_count": len(objectives),
        "mean_progress_pct": round(sum(progresses) / len(progresses), 2)
        if progresses else None,
        "by_status": by_status,
        "at_risk_or_overdue": [o["id"] for o in objectives
                               if o["status"] in ("at_risk", "overdue")],
        "objectives": objectives,
        "method": "objective progress = mean of available KR progress; "
                  "KR progress = (current-baseline)/(target-baseline), "
                  "baseline defaults 0 for direction=higher only; "
                  f"at_risk = progress >{AT_RISK_GAP_PCT:.0f}pts behind "
                  "elapsed period time",
    }
