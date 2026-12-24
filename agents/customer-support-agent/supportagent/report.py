"""analyze() assembly + Markdown report. Coverage first, always."""
from __future__ import annotations

from .analytics import csat_analytics, resolution_analytics
from .categorize import categorize_tickets
from .escalation import escalation_report
from .queue import build_queue


def analyze(ds, now=None, policy=None):
    queue = build_queue(ds, now=now, policy=policy)
    return {
        "coverage": ds.coverage(),
        "queue_summary": {k: v for k, v in queue.items() if k != "tickets"},
        "queue_top": queue["tickets"][:10],
        "categorization": {k: v for k, v in categorize_tickets(ds).items()
                           if k != "tickets"},
        "csat": csat_analytics(ds),
        "resolution_analytics": resolution_analytics(ds, policy=policy),
        "escalations": escalation_report(ds, now=now, policy=policy),
        "approval_gate": {
            "auto_send": False,
            "note": "Canned responses are drafts pending named human "
                    "approval; approval still does not send anything.",
        },
    }


def _fmt(value):
    return "unavailable" if value is None else str(value)


def render_markdown(report) -> str:
    cov, q = report["coverage"], report["queue_summary"]
    csat, res = report["csat"], report["resolution_analytics"]
    esc = report["escalations"]
    lines = ["# Customer Support Report", "",
             f"Data: **{cov['data_label']}**", "",
             "## Coverage",
             f"- Rows: {cov['rows']}; created range: {_fmt(cov['created_range'])}",
             f"- Mapped: {', '.join(cov['mapped_fields']) or 'none'}",
             f"- Missing (unavailable, never invented): "
             f"{', '.join(cov['missing_fields']) or 'none'}",
             "", "## Queue (as of " + q["now"] + ")",
             f"- Open: {q['open_tickets']} (breached {q['breached']}, "
             f"at-risk {q['at_risk']}, SLA unavailable {q['sla_unavailable']}, "
             f"unassigned {q['unassigned_open']})",
             f"- Open by priority: {q['open_by_priority']}",
             "", "## CSAT"]
    if csat.get("available"):
        lines += [f"- Mean {csat['mean_csat']}/5 from {csat['responses']} "
                  f"responses ({csat['response_rate_pct_of_all_tickets']}% "
                  f"of tickets); satisfied (4-5) {csat['satisfied_pct_4_or_5']}%",
                  f"- Distribution 1-5: {csat['distribution_1_to_5']}"]
    else:
        lines.append(f"- unavailable: {csat['reason']}")
    lines += ["", "## Resolution / first-response time"]
    for name in ("resolution_time", "first_response_time"):
        m = res[name]
        if m.get("available"):
            lines.append(
                f"- {name}: mean {m['mean_hours']}h, median "
                f"{m['median_hours']}h, p90 {m['p90_hours']}h "
                f"(n={m['count']}, excluded missing {m['excluded_missing']}, "
                f"negative {m['excluded_negative_duration']})")
        else:
            lines.append(f"- {name}: unavailable: {m['reason']}")
    lines += ["", "## Escalations (human review only)",
              f"- Flagged: {esc['flagged_for_human_review']} of "
              f"{esc['tickets_total']}; by rule: {esc['by_rule']}",
              "- Nothing was auto-escalated, assigned, or sent.",
              "", "## Approval gate",
              "- Canned responses are drafts only, pending named human "
              "approval. No auto-send, ever; approval does not send."]
    return "\n".join(lines) + "\n"
