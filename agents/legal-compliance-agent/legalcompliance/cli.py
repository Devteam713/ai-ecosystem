"""CLI: python3 -m legalcompliance <command> [file] [--as-of YYYY-MM-DD]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable sections are reported, not errors), 2 usage/input error.
Tracking only -- not legal advice.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import DISCLAIMER
from .checklists import checklist_runs
from .contracts import contract_register
from .documents import document_inventory
from .ingest import IngestError, load_register, resolve_as_of
from .obligations import obligation_tracker
from .report import analyze, render_markdown
from .risks import risk_register

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    reg = load_register(EXAMPLES / "synthetic_register.json")
    as_of = resolve_as_of(reg)  # fixed as_of in the synthetic file
    result = analyze(reg, as_of)
    return {"demo": True, "data_label": reg.coverage()["data_label"],
            "register_file": "examples/synthetic_register.json", **result}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="legalcompliance",
        description="Legal & compliance tracking register. " + DISCLAIMER)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="JSON register file")
        sp.add_argument("--as-of", default=None,
                        help="YYYY-MM-DD (default: file's as_of, else today)")
        return sp

    add("analyze", "coverage + all five registers")
    sp = add("contracts", "contract register + renewal/expiry alerts")
    sp.add_argument("--window-days", type=int, default=90)
    sp = add("obligations", "obligation/deadline tracker")
    sp.add_argument("--window-days", type=int, default=30)
    add("checklists", "compliance checklist runs")
    add("documents", "document inventory with versioning")
    add("risks", "risk register scoring (likelihood x impact, 1-5)")
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic register")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        reg = load_register(args.file)
        as_of = resolve_as_of(reg, args.as_of)
        if args.cmd == "analyze":
            out = analyze(reg, as_of)
        elif args.cmd == "contracts":
            out = contract_register(reg, as_of, args.window_days)
        elif args.cmd == "obligations":
            out = obligation_tracker(reg, as_of, args.window_days)
        elif args.cmd == "checklists":
            out = checklist_runs(reg)
        elif args.cmd == "documents":
            out = document_inventory(reg)
        elif args.cmd == "risks":
            out = risk_register(reg)
        elif args.cmd == "report":
            report = analyze(reg, as_of)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps({"disclaimer": DISCLAIMER, "synthetic": reg.synthetic,
                          **out}, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
