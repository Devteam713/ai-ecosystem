"""Corrective-actions tracker over supplied actions: owner/due/status,
overdue flags vs an as-of date. Missing owner/due = unavailable + flagged,
never assumed. Tracking only: this assigns nothing and changes nothing."""
from __future__ import annotations
from datetime import date, datetime, timezone
from .ingest import get, as_list, parse_date, text

STATUSES = ("open", "in_progress", "blocked", "done")
ALIASES = {"todo": "open", "pending": "open", "new": "open",
           "in progress": "in_progress", "doing": "in_progress",
           "wip": "in_progress", "completed": "done", "complete": "done",
           "closed": "done", "resolved": "done"}

def _status(v):
    s = str(v).strip().lower().replace("-", "_") if v else ""
    if s in STATUSES:
        return s, None
    if s in ALIASES:
        return ALIASES[s], None
    return "open", (f"unknown status {v!r} treated as open" if s
                    else "status unavailable; treated as open")

def track_actions(data, as_of=None):
    if isinstance(data, list):
        data = {"corrective_actions": data}
    raw = get(data, "corrective_actions", "actions", "action_items", "follow_ups")
    ref = parse_date(as_of) or parse_date(get(data, "as_of")) \
        or datetime.now(timezone.utc).date()
    items, warnings = [], []
    for i, item in enumerate(as_list(raw), 1):
        if not isinstance(item, dict):
            item = {"action": item}
        action = text(get(item, "action", "description", "title", "task"))
        owner = text(get(item, "owner", "assignee"))
        due = parse_date(get(item, "due", "due_date", "deadline"))
        status, warn = _status(get(item, "status", "state"))
        if warn:
            warnings.append(f"action {i}: {warn}")
        overdue = bool(due and status != "done" and due < ref)
        flags = []
        if not action:
            flags.append("action description unavailable")
        if not owner:
            flags.append("no owner supplied (unowned)")
        if not due:
            flags.append("no due date supplied")
        if overdue:
            flags.append(f"overdue by {(ref - due).days} day(s)")
        if status == "blocked":
            flags.append("blocked")
        items.append({
            "id": text(get(item, "id")) or f"A{i}",
            "action": action if action else "unavailable",
            "owner": owner if owner else "unavailable",
            "due": due.isoformat() if due else "unavailable",
            "status": status,
            "priority": text(get(item, "priority", "severity")) or "unavailable",
            "overdue": overdue,
            "days_overdue": (ref - due).days if overdue else 0,
            "flags": flags,
        })
    if not items:
        warnings.append("no corrective actions supplied; tracker unavailable")
    counts = {s: sum(1 for a in items if a["status"] == s) for s in STATUSES}
    return {
        "basis": "supplied actions only; overdue judged vs as_of date",
        "as_of": ref.isoformat(),
        "actions": items,
        "counts_by_status": counts,
        "total": len(items),
        "overdue": [a["id"] for a in items if a["overdue"]],
        "unowned": [a["id"] for a in items if a["owner"] == "unavailable"],
        "no_due_date": [a["id"] for a in items if a["due"] == "unavailable"],
        "completion_rate": (round(counts["done"] / len(items), 3)
                            if items else "unavailable"),
        "warnings": warnings,
    }
