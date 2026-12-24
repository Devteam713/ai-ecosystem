"""CLI: python3 -m supportagent <command> [file] [--map field=column,...]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable metrics reported in-band), 2 usage/input error.
There is deliberately no `send` command: drafts require named human
approval and even approval does not send (no transport exists).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analytics import csat_analytics, resolution_analytics
from .categorize import categorize_tickets
from .escalation import escalation_report
from .ingest import IngestError, load_dataset
from .queue import build_queue, parse_sla_override
from .report import analyze, render_markdown
from .responses import (ApprovalError, approve_draft, draft_response,
                        list_templates, reject_draft)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_NOW = "2026-01-15T12:00:00"  # fixed so demo numbers are reproducible


def _demo() -> dict:
    ds = load_dataset(EXAMPLES / "synthetic_tickets.csv")
    result = analyze(ds, now=DEMO_NOW)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real business's customer records",
        "file": "examples/synthetic_tickets.csv",
        "now": DEMO_NOW,
        **result,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="supportagent",
        description="Customer support queue/SLA/CSAT analytics over "
                    "CSV/JSON ticket exports. Drafts only - no auto-send.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text, timed=False):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="CSV or JSON ticket export")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. ticket_id=case_id,csat=rating")
        if timed:
            sp.add_argument("--now", default=None,
                            help="ISO timestamp to evaluate SLA timers at "
                                 "(default: current time)")
            sp.add_argument("--sla", default=None,
                            help="override SLA hours, e.g. urgent:1:4,high:4:24")
        return sp

    add("analyze", "coverage + queue + categories + CSAT + times + escalations",
        timed=True)
    add("queue", "open queue in priority order with SLA breach flags", timed=True)
    add("categorize", "keyword-rule category suggestions")
    add("csat", "CSAT tracking")
    add("analytics", "resolution / first-response time analytics", timed=True)
    add("escalations", "escalation-rule flags for human review", timed=True)
    sp = add("report", "full report as Markdown or JSON", timed=True)
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sp = add("draft", "draft a canned response (pending approval, never sent)")
    sp.add_argument("--ticket-id", required=True)
    sp.add_argument("--template", required=True,
                    help="template id; see `templates`")
    sp.add_argument("--out", default=None, help="write draft JSON to this file")
    sub.add_parser("templates", help="list canned response templates")
    sp = sub.add_parser("approve",
                        help="approve a draft JSON (named approver + --confirm; "
                             "approval does NOT send)")
    sp.add_argument("draft_file", help="draft JSON written by `draft --out`")
    sp.add_argument("--approver", required=True, help="named human approver")
    sp.add_argument("--confirm", action="store_true",
                    help="explicit confirmation that a human reviewed the draft")
    sp.add_argument("--out", default=None, help="write approved JSON to this file")
    sp = sub.add_parser("reject", help="reject a draft JSON")
    sp.add_argument("draft_file")
    sp.add_argument("--reviewer", required=True)
    sp.add_argument("--reason", default="")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        if args.cmd == "templates":
            print(json.dumps(list_templates(), indent=2))
            return 0
        if args.cmd in ("approve", "reject"):
            draft = json.loads(Path(args.draft_file).read_text(encoding="utf-8"))
            if args.cmd == "approve":
                out = approve_draft(draft, args.approver, confirm=args.confirm)
                if args.out:
                    Path(args.out).write_text(json.dumps(out, indent=2),
                                              encoding="utf-8")
                    out = {**out, "written": args.out}
            else:
                out = reject_draft(draft, args.reviewer, reason=args.reason)
            print(json.dumps(out, indent=2, default=str))
            return 0

        ds = load_dataset(args.file, map_override=args.map)
        policy = parse_sla_override(getattr(args, "sla", None))
        now = getattr(args, "now", None)
        if args.cmd == "analyze":
            out = analyze(ds, now=now, policy=policy)
        elif args.cmd == "queue":
            out = {"coverage": ds.coverage(),
                   **build_queue(ds, now=now, policy=policy)}
        elif args.cmd == "categorize":
            out = {"coverage": ds.coverage(), **categorize_tickets(ds)}
        elif args.cmd == "csat":
            out = {"coverage": ds.coverage(), "csat": csat_analytics(ds)}
        elif args.cmd == "analytics":
            out = {"coverage": ds.coverage(),
                   **resolution_analytics(ds, policy=policy)}
        elif args.cmd == "escalations":
            out = {"coverage": ds.coverage(),
                   **escalation_report(ds, now=now, policy=policy)}
        elif args.cmd == "draft":
            row = next((r for r in ds.rows
                        if str(r.get("ticket_id")) == args.ticket_id), None)
            if row is None:
                raise IngestError(f"ticket_id {args.ticket_id!r} not found "
                                  f"in {args.file}")
            out = draft_response(row, args.template)
            if args.out:
                Path(args.out).write_text(json.dumps(out, indent=2),
                                          encoding="utf-8")
                out = {**out, "written": args.out}
        elif args.cmd == "report":
            report = analyze(ds, now=now, policy=policy)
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
    except (IngestError, ApprovalError, ValueError, OSError,
            json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
