"""Full report assembly + Markdown rendering."""
from __future__ import annotations

from .briefing import briefing_pack
from .decisions import decision_log
from .delegations import delegation_tracker
from .priorities import priorities_board
from .review import weekly_review


def full_report(ws, as_of, reports_dir=None):
    return {
        "as_of": as_of.isoformat(),
        "priorities": priorities_board(ws, as_of),
        "decisions": decision_log(ws, as_of),
        "delegations": delegation_tracker(ws, as_of),
        "weekly_review": weekly_review(ws, as_of),
        "briefing": briefing_pack(ws, as_of, reports_dir),
    }


def render_markdown(report) -> str:
    board = report["priorities"]
    cov = board["coverage"]
    lines = [f"# Chief of Staff report - as of {report['as_of']}", "",
             f"Data: {cov['data_label']}",
             f"Sections: {cov['section_counts']}"
             + (f"; missing (unavailable): {cov['missing_sections']}"
                if cov["missing_sections"] else ""), "",
             "## Priorities board (Eisenhower)", ""]
    for it in board["board"]:
        quad = it["quadrant"] or "unranked (unavailable)"
        due = it["deadline"] or "no deadline"
        flag = " OVERDUE" if it["overdue"] else ""
        lines.append(f"{it['rank']}. [{quad}] {it['title']} "
                     f"({it['kind']}, due {due}){flag}")
        if it["unavailable_reason"]:
            lines.append(f"   - {it['unavailable_reason']}")
    log = report["decisions"]
    ft = log["followup_tracker"]
    lines += ["", "## Decisions and follow-ups", "",
              f"Decisions recorded: {log['decisions_recorded']}; follow-ups "
              f"open {ft['open']}, overdue {ft['overdue_open']}, due soon "
              f"{ft['due_soon_open']}, missing owner {ft['missing_owner_open']}, "
              f"missing due date {ft['missing_due_open']}."]
    for f in ft["followups"]:
        if f["closed"]:
            continue
        lines.append(f"- {f['title']} - owner {f['owner'] or 'unavailable'}, "
                     f"due {f['due'] or 'unavailable'}"
                     + (" OVERDUE" if f["overdue"] else ""))
    deleg = report["delegations"]
    lines += ["", "## Delegations", "",
              f"Open {deleg['open']}, overdue {deleg['overdue_open']}, "
              f"stale {deleg['stale_open']}, unassigned "
              f"{deleg['missing_assignee_open']}."]
    for name, w in deleg["workload_by_assignee"].items():
        lines.append(f"- {name}: {w['open']} open, {w['overdue']} overdue")
    rev = report["weekly_review"]
    lines += ["", "## Weekly review", "",
              f"Window {rev['window']['start']}..{rev['window']['end']}: "
              f"{rev['completed_count']} completed, "
              f"{len(rev['decisions_this_week'])} decisions, "
              f"{len(rev['deadlines_next_7_days'])} deadlines in next 7 days."]
    reports = report["briefing"]["agent_reports"]
    lines += ["", "## Agent reports", ""]
    if reports.get("available"):
        for r in reports["reports"]:
            label = " [SYNTHETIC]" if r["synthetic_labeled"] else ""
            lines.append(f"- {r['title']}{label} ({r['file']}, "
                         f"{r['word_count']} words)")
    else:
        lines.append(f"Unavailable: {reports['reason']}")
    return "\n".join(lines) + "\n"
