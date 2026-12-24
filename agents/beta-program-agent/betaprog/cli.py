"""CLI: python3 -m betaprog <demo|add|list|triage|exit|report>

JSON on stdout except `report` (Markdown by default). Exit 0 ok, 2
usage/input error. Store is a JSON file you own (--store, default
beta-store.json); `demo` reads the labeled synthetic example and writes
nothing. Tester PII is masked in list/report output; invites are never
sent and beta exit is never executed by this tool.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import (BetaError, add_exit_criterion, add_feedback, add_tester,
                   add_wave, empty_store, exit_readiness, load_store,
                   roster_summary, save_store, triage)
from .report import build_report, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "beta-store.json"


def _load_or_empty(path):
    return load_store(path) if Path(path).exists() else empty_store()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="betaprog",
        description="Masked tester roster, cohort/invite waves, feedback "
                    "triage, bug severity scoring, beta exit criteria.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run on labeled synthetic sample data")
    for name in ("list", "triage", "exit", "report"):
        sp = sub.add_parser(name)
        sp.add_argument("--store", default=DEFAULT_STORE)
        if name == "report":
            sp.add_argument("--format", choices=["markdown", "json"],
                            default="markdown")
            sp.add_argument("--out", default=None)

    sp = sub.add_parser("add", help="add tester|wave|feedback|criterion")
    sp.add_argument("kind", choices=["tester", "wave", "feedback",
                                     "criterion"])
    sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--name", default=None)
    sp.add_argument("--email", default=None)
    sp.add_argument("--status", default=None)
    sp.add_argument("--wave-id", default=None)
    sp.add_argument("--segment", default=None)
    sp.add_argument("--joined", default=None)
    sp.add_argument("--capacity", type=int, default=None)
    sp.add_argument("--title", default=None)
    sp.add_argument("--category", default="other")
    sp.add_argument("--sentiment", default=None,
                    help="positive|neutral|negative (supplied, never "
                         "inferred)")
    sp.add_argument("--tester-id", default=None)
    sp.add_argument("--impact", type=float, default=None, help="1..5")
    sp.add_argument("--frequency", type=float, default=None, help="1..5")
    sp.add_argument("--target", type=float, default=None)
    sp.add_argument("--current", type=float, default=None)
    sp.add_argument("--comparator", default=">=")
    sp.add_argument("--unit", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            store = load_store(EXAMPLES / "synthetic_beta.json")
            print(json.dumps({"demo": True, **build_report(store)},
                             indent=2, default=str))
            return 0
        if args.cmd == "add":
            store = _load_or_empty(args.store)
            if args.kind == "tester":
                out = add_tester(store, name=args.name, email=args.email,
                                 status=args.status or "invited",
                                 wave_id=args.wave_id,
                                 segment=args.segment, joined=args.joined)
            elif args.kind == "wave":
                out = add_wave(store, args.name, capacity=args.capacity,
                               status=args.status or "planned")
            elif args.kind == "feedback":
                out = add_feedback(store, args.title,
                                   category=args.category,
                                   sentiment=args.sentiment,
                                   status=args.status or "new",
                                   tester_id=args.tester_id,
                                   impact=args.impact,
                                   frequency=args.frequency)
            else:
                out = add_exit_criterion(store, args.name, args.target,
                                         current=args.current,
                                         comparator=args.comparator,
                                         unit=args.unit)
            save_store(args.store, store)
            print(json.dumps({"added": out, "store": args.store}, indent=2))
            return 0
        store = load_store(args.store)
        if args.cmd == "list":
            # Masked roster + waves/feedback/criteria; raw tester PII
            # never leaves through the CLI.
            print(json.dumps(
                {"data_label": store.get("label"),
                 "roster": roster_summary(store),
                 "feedback": store["feedback"],
                 "exit_criteria": store["exit_criteria"]},
                indent=2, default=str))
        elif args.cmd == "triage":
            print(json.dumps(triage(store), indent=2, default=str))
        elif args.cmd == "exit":
            print(json.dumps(exit_readiness(store), indent=2, default=str))
        elif args.cmd == "report":
            report = build_report(store)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text, end="" if text.endswith("\n") else "\n")
        return 0
    except (BetaError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
