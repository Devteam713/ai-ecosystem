"""Ticket queue: priority order, SLA timers, breach / at-risk flags.

Default SLA policy (hours, first-response / resolution) is a stated
local default, overridable per priority. It is NOT any vendor's SLA.
A ticket missing created_at or priority gets sla: unavailable with a
reason; timers are never invented. `now` is injectable for testing.
"""
from __future__ import annotations

from datetime import datetime

from .ingest import CLOSED_STATUSES, OPEN_STATUSES, parse_datetime

DEFAULT_SLA = {  # priority: (first_response_hours, resolution_hours)
    "urgent": (1.0, 4.0),
    "high": (4.0, 24.0),
    "normal": (8.0, 72.0),
    "low": (24.0, 120.0),
}
PRIORITY_WEIGHT = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
AT_RISK_FRACTION = 0.75


def parse_sla_override(text):
    """'urgent:1:4,high:4:24' -> merged policy dict."""
    policy = dict(DEFAULT_SLA)
    if not text:
        return policy
    for part in str(text).split(","):
        bits = part.strip().split(":")
        if len(bits) != 3 or bits[0] not in DEFAULT_SLA:
            raise ValueError(
                f"bad --sla entry {part!r}, want priority:first_hours:resolution_hours")
        try:
            fr, res = float(bits[1]), float(bits[2])
        except ValueError as e:
            raise ValueError(f"bad --sla hours in {part!r}") from e
        if fr <= 0 or res <= 0:
            raise ValueError("--sla hours must be positive")
        policy[bits[0]] = (fr, res)
    return policy


def _hours(start, end):
    return round((end - start).total_seconds() / 3600.0, 2)


def ticket_sla(row, now, policy=None):
    policy = policy or DEFAULT_SLA
    if not row.get("created_at"):
        return {"available": False,
                "reason": "created_at missing/unparseable - SLA unavailable"}
    if not row.get("priority"):
        return {"available": False,
                "reason": "priority missing/unknown - SLA unavailable"}
    fr_limit, res_limit = policy[row["priority"]]
    created = row["created_at"]
    age = _hours(created, now)
    # First response: actual if present, else elapsed-so-far.
    if row.get("first_response_at"):
        fr_elapsed = _hours(created, row["first_response_at"])
        fr_state = "responded"
    else:
        fr_elapsed, fr_state = age, "awaiting_first_response"
    if row.get("resolved_at"):
        res_elapsed, res_state = _hours(created, row["resolved_at"]), "resolved"
    else:
        res_elapsed, res_state = age, "unresolved"
    return {
        "available": True,
        "policy_hours": {"first_response": fr_limit, "resolution": res_limit},
        "age_hours": age,
        "first_response": {
            "state": fr_state, "elapsed_hours": fr_elapsed,
            "remaining_hours": round(fr_limit - fr_elapsed, 2),
            "breached": fr_elapsed > fr_limit,
            "at_risk": fr_state == "awaiting_first_response"
                       and AT_RISK_FRACTION * fr_limit <= fr_elapsed <= fr_limit,
        },
        "resolution": {
            "state": res_state, "elapsed_hours": res_elapsed,
            "remaining_hours": round(res_limit - res_elapsed, 2),
            "breached": res_elapsed > res_limit,
            "at_risk": res_state == "unresolved"
                       and AT_RISK_FRACTION * res_limit <= res_elapsed <= res_limit,
        },
    }


def build_queue(ds, now=None, policy=None):
    now = parse_datetime(now) if isinstance(now, str) else (now or datetime.now())
    if now is None:
        raise ValueError("unparseable --now timestamp")
    policy = policy or DEFAULT_SLA
    entries, closed, unknown_status = [], 0, 0
    for row in ds.rows:
        status = row.get("status")
        if status in CLOSED_STATUSES:
            closed += 1
            continue
        if status not in OPEN_STATUSES:
            unknown_status += 1  # included, flagged; never assumed closed
        sla = ticket_sla(row, now, policy)
        entries.append({
            "ticket_id": row.get("ticket_id"),
            "subject": row.get("subject"),
            "customer": row.get("customer"),
            "priority": row.get("priority"),
            "status": status,
            "status_unknown": status not in OPEN_STATUSES,
            "category": row.get("category"),
            "assignee": row.get("assignee"),
            "created_at": row["created_at"].isoformat()
                          if row.get("created_at") else None,
            "sla": sla,
            "breach": bool(sla.get("available") and (
                sla["first_response"]["breached"]
                or sla["resolution"]["breached"])),
            "at_risk": bool(sla.get("available") and (
                sla["first_response"]["at_risk"]
                or sla["resolution"]["at_risk"])),
        })

    def sort_key(e):
        remaining = (e["sla"]["resolution"]["remaining_hours"]
                     if e["sla"].get("available") else float("inf"))
        return (0 if e["breach"] else 1 if e["at_risk"] else 2,
                PRIORITY_WEIGHT.get(e["priority"], 4),
                remaining,
                e["created_at"] or "9999")

    entries.sort(key=sort_key)
    by_priority = {}
    for e in entries:
        by_priority[e["priority"] or "unknown"] = \
            by_priority.get(e["priority"] or "unknown", 0) + 1
    return {
        "now": now.isoformat(),
        "sla_policy_hours": {k: {"first_response": v[0], "resolution": v[1]}
                             for k, v in policy.items()},
        "open_tickets": len(entries),
        "closed_or_resolved_excluded": closed,
        "unknown_status_included_flagged": unknown_status,
        "breached": sum(1 for e in entries if e["breach"]),
        "at_risk": sum(1 for e in entries if e["at_risk"]),
        "sla_unavailable": sum(1 for e in entries
                               if not e["sla"].get("available")),
        "unassigned_open": sum(1 for e in entries if not e["assignee"]),
        "open_by_priority": by_priority,
        "queue_order": "breached, then at-risk, then priority, then "
                       "least resolution time remaining",
        "tickets": entries,
    }
