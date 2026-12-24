"""CLI: python3 -m launchmgr <demo|add|list|check|gate|approve-comms|report>

JSON on stdout except `report` (Markdown by default). Exit 0 ok
(unavailable values reported in-band), 2 usage/input error. Store is a
JSON file you own (--store, default launch-store.json); `demo` reads the
labeled synthetic example and writes nothing. Nothing here executes a
launch or sends comms.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import (LaunchError, add_checklist_item, add_comms, add_milestone,
                   add_risk, approve_comms, empty_store, go_no_go, load_store,
                   record_gate_decision, run_checklist, save_store)
from .report import build_report, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "launch-store.json"
DEMO_AS_OF = "2026-12-24"  # fixed so synthetic demo numbers are stable


def _load_or_empty(path):
    return load_store(path) if Path(path).exists() else empty_store()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="launchmgr",
        description="Launch checklist runs, go/no-go gate, timeline, "
                    "risk/blocker register, approval-gated comms drafts.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run on labeled synthetic sample data")
    for name in ("list", "check", "gate", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--store", default=DEFAULT_STORE)
        sp.add_argument("--as-of", default=None, help="YYYY-MM-DD")
        if name == "check":
            sp.add_argument("--record", action="store_true",
                            help="append this run to the store")
        if name == "gate":
            sp.add_argument("--decision", default=None,
                            choices=["go", "no_go", "conditional_go"],
                            help="record a decision (needs --approver)")
            sp.add_argument("--approver", default=None,
                            help="named human approver")
            sp.add_argument("--rationale", default=None)
        if name == "report":
            sp.add_argument("--format", choices=["markdown", "json"],
                            default="markdown")
            sp.add_argument("--out", default=None)
    sp = sub.add_parser("approve-comms")
    sp.add_argument("comms_id")
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--approver", required=True, help="named human approver")
    sp.add_argument("--decision", choices=["approved", "rejected"],
                    default="approved")

    sp = sub.add_parser("add", help="add checklist|milestone|risk|comms")
    sp.add_argument("kind", choices=["checklist", "milestone", "risk",
                                     "comms"])
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--title", default=None)
    sp.add_argument("--category", default="general")
    sp.add_argument("--status", default=None)
    sp.add_argument("--owner", default=None)
    sp.add_argument("--required", action=argparse.BooleanOptionalAction,
                    default=True)
    sp.add_argument("--due", default=None)
    sp.add_argument("--date", default=None)
    sp.add_argument("--kind-of-risk", dest="risk_kind", default="risk",
                    choices=["risk", "blocker"])
    sp.add_argument("--severity", default="medium")
    sp.add_argument("--mitigation", default=None)
    sp.add_argument("--channel", default=None)
    sp.add_argument("--audience", default=None)
    sp.add_argument("--body", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            store = load_store(EXAMPLES / "synthetic_launch.json")
            report = build_report(store, as_of=DEMO_AS_OF)
            print(json.dumps({"demo": True, "as_of": DEMO_AS_OF, **report},
                             indent=2, default=str))
            return 0
        if args.cmd == "add":
            store = _load_or_empty(args.store)
            if args.kind == "checklist":
                out = add_checklist_item(
                    store, args.title, category=args.category,
                    status=args.status or "pending", owner=args.owner,
                    required=args.required, due=args.due)
            elif args.kind == "milestone":
                out = add_milestone(store, args.title,
                                    milestone_date=args.date,
                                    status=args.status or "pending",
                                    owner=args.owner)
            elif args.kind == "risk":
                out = add_risk(store, args.title, kind=args.risk_kind,
                               severity=args.severity,
                               status=args.status or "open",
                               owner=args.owner,
                               mitigation=args.mitigation)
            else:
                out = add_comms(store, args.title, args.channel,
                                audience=args.audience, body=args.body,
                                status=args.status or "draft")
            save_store(args.store, store)
            print(json.dumps({"added": out, "store": args.store}, indent=2))
            return 0
        if args.cmd == "approve-comms":
            store = load_store(args.store)
            out = approve_comms(store, args.comms_id, args.approver,
                                decision=args.decision)
            save_store(args.store, store)
            print(json.dumps({"comms": out, "store": args.store}, indent=2))
            return 0
        store = load_store(args.store)
        if args.cmd == "list":
            print(json.dumps(store, indent=2, default=str))
        elif args.cmd == "check":
            run = run_checklist(store, as_of=args.as_of,
                                record=args.record)
            if args.record:
                save_store(args.store, store)
            print(json.dumps(run, indent=2))
        elif args.cmd == "gate":
            if args.decision:
                rec = record_gate_decision(store, args.decision,
                                           args.approver,
                                           rationale=args.rationale,
                                           as_of=args.as_of)
                save_store(args.store, store)
                print(json.dumps({"recorded": rec}, indent=2))
            else:
                print(json.dumps(go_no_go(store, as_of=args.as_of),
                                 indent=2))
        elif args.cmd == "report":
            report = build_report(store, as_of=args.as_of)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text, end="" if text.endswith("\n") else "\n")
        return 0
    except (LaunchError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
