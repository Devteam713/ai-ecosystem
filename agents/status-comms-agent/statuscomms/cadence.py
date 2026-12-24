"""Update-cadence tracker: gaps between supplied updates vs a supplied
cadence, and overdue next-update flags vs an as-of time. Cadence is never
invented: without cadence_minutes, overdue is unavailable. A resolved
incident closes the cadence (no next update due)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from .ingest import get, as_list, parse_datetime, text

def cadence_tracker(data, as_of=None):
    warnings = []
    cadence = get(data, "cadence_minutes", "update_cadence_minutes", "cadence")
    if isinstance(cadence, bool) or not isinstance(cadence, (int, float)) or cadence <= 0:
        cadence = None
        warnings.append("cadence_minutes unavailable (not supplied); "
                        "overdue cannot be judged")
    updates = []
    for u in as_list(get(data, "updates", "status_updates", "posts")):
        if not isinstance(u, dict):
            u = {"message": u}
        when = parse_datetime(get(u, "posted_at", "timestamp", "time", "at"))
        updates.append({
            "posted_at": when,
            "status": (text(get(u, "status", "state")) or "unavailable").lower(),
            "message": text(get(u, "message", "body", "text")) or "unavailable",
        })
    dated = sorted([u for u in updates if u["posted_at"]],
                   key=lambda u: u["posted_at"])
    undated = len(updates) - len(dated)
    if undated:
        warnings.append(f"{undated} update(s) with unavailable timestamp excluded from gaps")
    if not dated:
        warnings.append("no timestamped updates supplied; cadence unavailable")
    gaps = []
    for prev, cur in zip(dated, dated[1:]):
        minutes = round((cur["posted_at"] - prev["posted_at"]).total_seconds() / 60, 1)
        gaps.append({
            "from": prev["posted_at"].isoformat(),
            "to": cur["posted_at"].isoformat(),
            "gap_minutes": minutes,
            "exceeded_cadence": (minutes > cadence) if cadence else "unavailable",
        })
    ref = parse_datetime(as_of) or parse_datetime(get(data, "as_of")) \
        or datetime.now(timezone.utc)
    last = dated[-1] if dated else None
    resolved = bool(last and last["status"] == "resolved") or \
        str(get(data, "status") or "").strip().lower() == "resolved"
    next_due, overdue, overdue_by = None, "unavailable", None
    if resolved:
        overdue = False
    elif last and cadence:
        next_due = last["posted_at"] + timedelta(minutes=cadence)
        overdue = ref > next_due
        overdue_by = round((ref - next_due).total_seconds() / 60, 1) if overdue else 0
    return {
        "basis": "supplied updates + supplied cadence only",
        "as_of": ref.isoformat(),
        "cadence_minutes": cadence if cadence else "unavailable",
        "updates": [{"posted_at": u["posted_at"].isoformat(),
                     "status": u["status"], "message": u["message"]}
                    for u in dated],
        "update_count": len(dated),
        "gaps": gaps,
        "gaps_exceeding_cadence": (sum(1 for g in gaps if g["exceeded_cadence"] is True)
                                   if cadence else "unavailable"),
        "last_update_at": last["posted_at"].isoformat() if last else "unavailable",
        "resolved": resolved,
        "next_update_due": (next_due.isoformat() if next_due
                            else "none (resolved)" if resolved else "unavailable"),
        "next_update_overdue": overdue,
        "overdue_by_minutes": overdue_by if overdue_by is not None else "unavailable",
        "warnings": warnings,
    }
