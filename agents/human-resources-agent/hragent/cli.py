"""CLI: python3 -m hragent <command> [file] [--as-of YYYY-MM-DD]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable sections are reported, not errors), 2 usage/input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .analytics import analytics
from .directory import directory
from .ingest import IngestError, load_hr, parse_date
from .onboarding import onboarding
from .policies import policies
from .pto import pto
from .report import analyze, render_markdown
from .reviews import reviews
from .training import training

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = date(2026, 12, 1)  # matches the synthetic sample's as_of


def _demo() -> dict:
    data = load_hr(EXAMPLES / "synthetic_hr.json")
    result = analyze(data, DEMO_AS_OF)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real company's employees",
        "file": "examples/synthetic_hr.json",
        "as_of": DEMO_AS_OF.isoformat(),
        **result,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="hragent",
        description="HR admin/planning math over a supplied JSON/CSV "
                    "export. Not legal/HR advice.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="HR JSON (sections) or employees CSV")
        sp.add_argument("--as-of", default=None,
                        help="YYYY-MM-DD (default: today)")
        return sp

    add("analyze", "coverage + all sections")
    sp = add("directory", "employee directory (PII masked)")
    sp.add_argument("--search", default=None)
    sp.add_argument("--department", default=None)
    sp.add_argument("--include-terminated", action="store_true")
    add("onboarding", "onboarding checklist completion + overdue")
    add("pto", "PTO balances, requests, overlap conflicts")
    add("reviews", "review cycles: due/completed/overdue, ratings")
    sp = add("training", "training/certification expiry alerts")
    sp.add_argument("--expiring-within", type=int, default=60)
    add("analytics", "headcount + trailing-12m turnover")
    add("policies", "policy acknowledgment tracking")
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        as_of = parse_date(args.as_of) if args.as_of else date.today()
        if as_of is None:
            raise IngestError(f"invalid --as-of date: {args.as_of!r} "
                              "(use YYYY-MM-DD)")
        data = load_hr(args.file)
        if args.cmd == "analyze":
            out = analyze(data, as_of)
        elif args.cmd == "directory":
            out = directory(data, search=args.search,
                            department=args.department,
                            include_terminated=args.include_terminated)
        elif args.cmd == "onboarding":
            out = onboarding(data, as_of)
        elif args.cmd == "pto":
            out = pto(data, as_of)
        elif args.cmd == "reviews":
            out = reviews(data, as_of)
        elif args.cmd == "training":
            out = training(data, as_of, args.expiring_within)
        elif args.cmd == "analytics":
            out = analytics(data, as_of)
        elif args.cmd == "policies":
            out = policies(data)
        elif args.cmd == "report":
            report = analyze(data, as_of)
            text = (json.dumps(report, indent=2, default=str)
                    if args.format == "json" else render_markdown(report))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        else:  # pragma: no cover
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
