"""CLI: python3 -m chiefofstaff <command> [file] [--as-of YYYY-MM-DD]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable sections are reported, not errors), 2 usage/input error.
Local files only: no network, no connectors, no sends.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .briefing import briefing_pack
from .decisions import decision_log
from .delegations import delegation_tracker
from .meetings import meeting_prep
from .priorities import priorities_board
from .report import full_report, render_markdown
from .review import weekly_review
from .store import WorkspaceError, load_workspace, resolve_as_of

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    ws = load_workspace(EXAMPLES / "synthetic_workspace.json")
    as_of = resolve_as_of(ws)
    board = priorities_board(ws, as_of)
    log = decision_log(ws, as_of)
    deleg = delegation_tracker(ws, as_of)
    review = weekly_review(ws, as_of)
    prep = meeting_prep(EXAMPLES / "synthetic_meeting_notes.md")
    pack = briefing_pack(ws, as_of, EXAMPLES / "agent-reports")
    ft = log["followup_tracker"]
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real operation's records",
        "as_of": as_of.isoformat(),
        "workspace_file": "examples/synthetic_workspace.json",
        "coverage": board["coverage"],
        "priorities": {
            "open_items": board["open_items"],
            "overdue_open": board["overdue_open"],
            "by_quadrant": board["by_quadrant"],
            "unranked_ids": board["unranked_ids"],
            "ranked_titles": [f"{it['rank']}. [{it['quadrant'] or 'unranked'}] "
                              f"{it['title']}" for it in board["board"]],
        },
        "decisions_and_followups": {
            "decisions_recorded": log["decisions_recorded"],
            "followups_open": ft["open"], "followups_overdue": ft["overdue_open"],
            "followups_due_soon": ft["due_soon_open"],
            "missing_owner_open": ft["missing_owner_open"],
            "missing_due_open": ft["missing_due_open"],
        },
        "delegations": {
            "open": deleg["open"], "overdue_open": deleg["overdue_open"],
            "stale_open": deleg["stale_open"],
            "workload_by_assignee": deleg["workload_by_assignee"],
        },
        "weekly_review": {
            "window": review["window"],
            "completed_count": review["completed_count"],
            "decisions_this_week": len(review["decisions_this_week"]),
            "deadlines_next_7_days": [it["id"] for it in
                                      review["deadlines_next_7_days"]],
        },
        "meeting_prep": {
            "file": "examples/synthetic_meeting_notes.md",
            "title": prep["title"], "attendees": prep["attendees"],
            "agenda_items": len(prep["agenda"]) if isinstance(prep["agenda"], list) else None,
            "open_questions": prep["open_questions"],
            "open_action_items": prep["open_action_items"],
        },
        "briefing_pack": {
            "agent_reports_available": pack["agent_reports"].get("available"),
            "report_count": pack["agent_reports"].get("report_count"),
            "report_titles": [r["title"] for r in
                              pack["agent_reports"].get("reports", [])],
        },
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="chiefofstaff",
        description="Chief of staff over a local workspace JSON file.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_ws(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="workspace JSON file")
        sp.add_argument("--as-of", default=None,
                        help="reference date YYYY-MM-DD (default: workspace "
                             "as_of, else today)")
        return sp

    add_ws("board", "Eisenhower priorities board (goals + projects)")
    add_ws("decisions", "decision log + follow-up tracker")
    add_ws("delegations", "delegation tracker + workload by assignee")
    add_ws("weekly-review", "7-day weekly review")
    sp = add_ws("briefing", "briefing pack (+ agent reports if present)")
    sp.add_argument("--reports", default=None,
                    help="directory of other agents' .md/.txt/.json reports")
    sp = add_ws("report", "full report as Markdown or JSON")
    sp.add_argument("--reports", default=None)
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sp = sub.add_parser("meeting-prep", help="prep brief from supplied notes")
    sp.add_argument("file", help="meeting notes .md/.txt file")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        if args.cmd == "meeting-prep":
            print(json.dumps(meeting_prep(args.file), indent=2, default=str))
            return 0
        ws = load_workspace(args.file)
        as_of = resolve_as_of(ws, args.as_of)
        if args.cmd == "board":
            out = priorities_board(ws, as_of)
        elif args.cmd == "decisions":
            out = decision_log(ws, as_of)
        elif args.cmd == "delegations":
            out = delegation_tracker(ws, as_of)
        elif args.cmd == "weekly-review":
            out = weekly_review(ws, as_of)
        elif args.cmd == "briefing":
            out = briefing_pack(ws, as_of, args.reports)
        elif args.cmd == "report":
            report = full_report(ws, as_of, args.reports)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out, "format": args.format}))
            else:
                print(text)
            return 0
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (WorkspaceError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
