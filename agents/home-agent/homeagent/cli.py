"""CLI: python3 -m homeagent <command> [file] [--as-of YYYY-MM-DD]
JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable values are reported in-band), 2 usage/input error."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .chores import chore_schedule, completion_summary
from .ingest import HomeError, as_of_date, coverage, load_home, parse_date
from .inventory import inventory_summary, warranty_register
from .report import render_markdown, summarize
from .schedule import bills_summary, maintenance_schedule

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    data = load_home(EXAMPLES / "synthetic_home.json")
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - invented household, "
                          "not Erik's or any real home's records",
            **summarize(data, as_of_date(data))}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="homeagent",
        description="Household inventory, maintenance, bills, warranties "
                    "and chore rotation over a JSON file you supply.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="home JSON file")
        sp.add_argument("--as-of", default=None,
                        help="YYYY-MM-DD (default: file's as_of or today)")
        sp.add_argument("--window-days", type=int, default=30)
        return sp

    add("summary", "everything: inventory+maintenance+bills+warranties+chores")
    sp = add("inventory", "household inventory by item/room/value")
    sp.add_argument("--room", default=None)
    sp = add("maintenance", "maintenance schedule with due alerts")
    sp.add_argument("--alerts-only", action="store_true")
    sp = add("bills", "bills/subscriptions, due alerts, monthly total")
    sp.add_argument("--alerts-only", action="store_true")
    sp = add("warranties", "warranty register with expiry alerts")
    sp.add_argument("--alerts-only", action="store_true")
    sp = add("chores", "chore rotation schedule + completion log")
    sp.add_argument("--days", type=int, default=14)
    sp.add_argument("--start", default=None,
                    help="schedule start YYYY-MM-DD (default as-of)")
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        data = load_home(args.file)
        as_of = as_of_date(data, args.as_of)
        wd = args.window_days
        if args.cmd == "summary":
            out = summarize(data, as_of, wd)
        elif args.cmd == "inventory":
            out = {"coverage": coverage(data, as_of),
                   **inventory_summary(data, as_of, wd, room=args.room)}
        elif args.cmd == "maintenance":
            out = {"coverage": coverage(data, as_of),
                   **maintenance_schedule(data, as_of, wd,
                                          alerts_only=args.alerts_only)}
        elif args.cmd == "bills":
            out = {"coverage": coverage(data, as_of),
                   **bills_summary(data, as_of, wd,
                                   alerts_only=args.alerts_only)}
        elif args.cmd == "warranties":
            out = {"coverage": coverage(data, as_of),
                   **warranty_register(data, as_of, wd,
                                       alerts_only=args.alerts_only)}
        elif args.cmd == "chores":
            start = parse_date(args.start, "start") or as_of
            out = {"coverage": coverage(data, as_of),
                   "schedule": chore_schedule(data, start, args.days),
                   "completion": completion_summary(data)}
        elif args.cmd == "report":
            summary = summarize(data, as_of, wd)
            text = (json.dumps(summary, indent=2, default=str)
                    if args.format == "json" else render_markdown(summary))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (HomeError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
