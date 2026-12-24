"""Escalation rules: flag for human review, never auto-escalate/send.

Every flag names the rule that fired. Suggested level is advice for a
human lead; this tool changes no ticket state anywhere.
"""
from __future__ import annotations

from datetime import datetime

from .categorize import categorize_text
from .ingest import CLOSED_STATUSES, parse_datetime
from .queue import ticket_sla

LEVELS = {"lead_review": 1, "senior_escalation": 2, "specialist_review": 2}


def escalation_report(ds, now=None, policy=None):
    now = parse_datetime(now) if isinstance(now, str) else (now or datetime.now())
    if now is None:
        raise ValueError("unparseable --now timestamp")
    flagged = []
    for row in ds.rows:
        reasons = []  # (rule, level, detail)
        status = row.get("status")
        is_open = status not in CLOSED_STATUSES
        sla = ticket_sla(row, now, policy)
        if is_open and sla.get("available"):
            if sla["resolution"]["breached"]:
                reasons.append(("resolution_sla_breach", "senior_escalation",
                                f"open {sla['resolution']['elapsed_hours']}h vs "
                                f"{sla['policy_hours']['resolution']}h SLA"))
            elif sla["resolution"]["at_risk"] and row.get("priority") == "urgent":
                reasons.append(("urgent_at_risk", "lead_review",
                                "urgent ticket past 75% of resolution SLA"))
            if sla["first_response"]["breached"] \
                    and sla["first_response"]["state"] == "awaiting_first_response":
                reasons.append(("first_response_sla_breach", "lead_review",
                                f"no first response after "
                                f"{sla['first_response']['elapsed_hours']}h vs "
                                f"{sla['policy_hours']['first_response']}h SLA"))
        if is_open and row.get("priority") in ("urgent", "high") \
                and not row.get("assignee"):
            reasons.append(("unassigned_high_priority", "lead_review",
                            f"{row['priority']} ticket has no assignee"))
        if status == "reopened":
            reasons.append(("reopened_ticket", "lead_review",
                            "ticket was reopened after resolution"))
        if row.get("csat") is not None and row["csat"] <= 2:
            reasons.append(("low_csat", "lead_review",
                            f"CSAT {row['csat']:g}/5 - human follow-up, "
                            "draft only with approval"))
        suggestion = categorize_text(row.get("subject"), row.get("body"))
        if suggestion["category"] == "security" and is_open:
            reasons.append(("security_category", "specialist_review",
                            f"matched {suggestion['matched_keywords']}"))
        if reasons:
            level = max((lvl for _, lvl, _ in reasons),
                        key=lambda lvl: LEVELS[lvl])
            flagged.append({
                "ticket_id": row.get("ticket_id"),
                "subject": row.get("subject"),
                "priority": row.get("priority"),
                "status": status,
                "assignee": row.get("assignee"),
                "suggested_level": level,
                "reasons": [{"rule": r, "level": lvl, "detail": d}
                            for r, lvl, d in reasons],
            })
    flagged.sort(key=lambda f: -LEVELS[f["suggested_level"]])
    by_rule = {}
    for f in flagged:
        for r in f["reasons"]:
            by_rule[r["rule"]] = by_rule.get(r["rule"], 0) + 1
    return {
        "now": now.isoformat(),
        "tickets_total": ds.row_count,
        "flagged_for_human_review": len(flagged),
        "by_rule": by_rule,
        "auto_escalated": False,
        "note": "Flags only. A human decides and acts in their own system; "
                "nothing was escalated, assigned, or sent.",
        "tickets": flagged,
    }
