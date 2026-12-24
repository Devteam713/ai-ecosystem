"""CLI: python3 -m secaware <command> [file] [--as-of YYYY-MM-DD]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable sections reported in-band), 2 usage/input error.
Tracker only: reads supplied results; sends nothing, creates no lures.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analytics import (campaign_tracker, content_calendar,
                        department_risk_trend, policy_tracking,
                        training_tracking)
from .ingest import IngestError, load_dataset, parse_date
from .report import analyze, render_markdown, resolve_as_of

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo():
    ds = load_dataset(EXAMPLES / "synthetic_awareness.json")
    result = analyze(ds)
    camp = result["campaigns"]
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not a "
                      "real organization's records",
        "boundary": result["boundary"],
        "file": "examples/synthetic_awareness.json",
        "coverage": result["coverage"], "as_of": result["as_of"],
        "overall_rates": camp["overall_rates"],
        "campaigns": [{k: c[k] for k in
                       ("campaign_id", "date", "sent", "opened", "clicked",
                        "reported", "rates")} for c in camp["campaigns"]],
        "repeat_clickers": camp["repeat_clickers"],
        "training": {k: result["training"][k] for k in
                     ("records", "completed", "completion_rate_pct",
                      "overdue_count", "by_department")},
        "policies": {k: result["policies"][k] for k in
                     ("records", "completed", "completion_rate_pct",
                      "overdue_count", "by_department")},
        "calendar": {k: result["calendar"][k] for k in
                     ("items_total", "upcoming_count", "next_upcoming",
                      "gap_months", "overdue_planned")},
        "department_risk": result["department_risk"],
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="secaware",
        description="Security-awareness tracker over supplied results "
                    "(authorized internal programs; sends nothing).")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="JSON bundle or campaign CSV")
        sp.add_argument("--as-of", default=None,
                        help="YYYY-MM-DD (default: as_of in file, else today)")
        return sp

    add("analyze", "coverage + all sections")
    sp = add("campaigns", "campaign tracker + repeat clickers (masked)")
    sp.add_argument("--repeat-threshold", type=int, default=2)
    add("training", "training completion tracking")
    add("policies", "policy acknowledgment tracking")
    add("calendar", "awareness content calendar")
    add("risk", "department risk trend")
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)
    sub.add_parser("demo", help="run on labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        ds = load_dataset(args.file)
        as_of = parse_date(args.as_of) if args.as_of else None
        if args.as_of and as_of is None:
            raise IngestError(f"invalid --as-of date: {args.as_of}")
        as_of = resolve_as_of(ds, as_of)
        if args.cmd == "analyze":
            out = analyze(ds, as_of)
        elif args.cmd == "campaigns":
            out = campaign_tracker(ds, args.repeat_threshold)
        elif args.cmd == "training":
            out = training_tracking(ds, as_of)
        elif args.cmd == "policies":
            out = policy_tracking(ds, as_of)
        elif args.cmd == "calendar":
            out = content_calendar(ds, as_of)
        elif args.cmd == "risk":
            out = department_risk_trend(ds, as_of)
        elif args.cmd == "report":
            report = analyze(ds, as_of)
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
