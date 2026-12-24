"""Escalation rules. The supervisor escalates to Erik; it does not
auto-fix, deploy, push, or spend. Every escalation names the recommended
action and that Erik's approval is required before any fix/deploy.
"""
from __future__ import annotations

from datetime import datetime, timezone


def evaluate_escalations(health: dict | None, tasks: list[dict],
                         now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    out: list[dict] = []

    def esc(level, subject, reason, action):
        out.append({"level": level, "subject": subject, "reason": reason,
                    "recommended_action": action,
                    "requires_erik_approval": True,
                    "auto_fix": False})

    for r in (health or {}).get("results", []):
        for i in r["issues"]:
            if i["code"] == "tests_failed":
                esc("critical", r["name"],
                    f"test suite failing: {i['detail']}",
                    "Erik reviews failure; fix only on his approval")
            elif i["code"] == "missing_dir":
                esc("critical", r["name"], i["detail"],
                    "Erik confirms whether agent was moved/deleted")
            elif i["code"] == "env_file_present":
                esc("high", r["name"], i["detail"],
                    "Erik verifies .env is untracked; rotate if exposed")
            elif i["code"] == "stale_output":
                esc("normal", r["name"], i["detail"],
                    "Erik decides: refresh, archive, or leave parked")
    for t in tasks:
        if t["status"] in ("done", "failed"):
            if t["status"] == "failed":
                esc("high", t["id"],
                    f"task failed: {t['title']} "
                    f"(assignee {t['assignee'] or 'unavailable'})",
                    "Erik decides retry, reassign, or drop")
            continue
        if t["priority"] == "critical" and not t["assignee"]:
            esc("critical", t["id"],
                f"critical task unassigned: {t['title']}",
                "Erik assigns an agent or does it himself")
        if t["status"] == "blocked":
            esc("high", t["id"],
                f"task blocked: {t['title']} "
                f"(assignee {t['assignee'] or 'unavailable'})",
                "Erik unblocks or reassigns")
        if t.get("due"):
            try:
                due = datetime.fromisoformat(
                    t["due"].replace("Z", "+00:00"))
                if due.tzinfo is None:
                    due = due.replace(tzinfo=timezone.utc)
                if due < now:
                    esc("high", t["id"],
                        f"task overdue since {t['due']}: {t['title']}",
                        "Erik reprioritizes or closes it")
            except ValueError:
                esc("normal", t["id"],
                    f"task due date unparseable: {t['due']!r}",
                    "Fix the due date format (ISO 8601)")
    order = {"critical": 0, "high": 1, "normal": 2}
    return sorted(out, key=lambda e: order.get(e["level"], 3))
