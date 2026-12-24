"""CLI: python3 -m marketingagent <command> [file] [--map field=column,...]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable metrics are reported, not errors), 2 usage/input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .abtest import (abtest_from_dataset, required_sample_size,
                     two_proportion_ztest)
from .budget import recommend_budget
from .calendar import calendar_report, plan_calendar
from .funnel import funnel_report
from .ingest import IngestError, load_dataset, parse_date
from .metrics import campaign_summary
from .report import analyze, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
# Fixed reference date so the demo is deterministic; labeled in output.
DEMO_REFERENCE_DATE = date(2026, 12, 24)


def _demo() -> dict:
    campaigns = load_dataset(EXAMPLES / "synthetic_campaigns.csv")
    calendar_ds = load_dataset(EXAMPLES / "synthetic_calendar.csv")
    ab_ds = load_dataset(EXAMPLES / "synthetic_abtest.csv")
    summary = campaign_summary(campaigns)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real business's records",
        "campaigns_file": "examples/synthetic_campaigns.csv",
        "rows": campaigns.row_count,
        "coverage": summary["coverage"],
        "totals": summary["totals"],
        "overall_metrics": summary["overall_metrics"],
        "by_channel": summary["by_channel"],
        "funnel": funnel_report(campaigns),
        "budget_recommendation_example": {
            "note": "model estimate on synthetic data, budget 64000 "
                    "(same period length as the observed window)",
            **recommend_budget(campaigns, 64000)},
        "calendar_example": {
            "file": "examples/synthetic_calendar.csv",
            "reference_date_note": "fixed demo reference date",
            **calendar_report(calendar_ds, today=DEMO_REFERENCE_DATE)},
        "abtest_example": {
            "file": "examples/synthetic_abtest.csv",
            **abtest_from_dataset(ab_ds)},
        "sample_size_example": required_sample_size(0.05, 0.20),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="marketingagent",
        description="Marketing analytics over CSV/JSON exports you supply.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="CSV or JSON data file")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. "
                             "spend=amount_spent,date=when,channel=platform")
        return sp

    sp = add("analyze", "coverage + metrics + funnel (+ budget model)")
    sp.add_argument("--budget", type=float, default=None)
    add("metrics", "campaign tracking + channel/campaign efficiency")
    sp = add("budget", "budget allocation by marginal return (model)")
    sp.add_argument("--budget", type=float, required=True)
    sp.add_argument("--elasticity", type=float, default=0.7,
                    help="assumed elasticity fallback when a channel "
                         "cannot be fitted (default 0.7)")
    sp.add_argument("--min-share", type=float, default=0.05)
    sp.add_argument("--max-share", type=float, default=0.60)
    add("funnel", "funnel report (stage data or campaign aggregates)")
    sp = add("calendar", "content-calendar report")
    sp.add_argument("--today", default=None,
                    help="reference date YYYY-MM-DD (default: today)")
    sp = sub.add_parser("plan", help="draft empty content-calendar slots")
    sp.add_argument("--start", required=True, help="start date YYYY-MM-DD")
    sp.add_argument("--weeks", type=int, default=4)
    sp.add_argument("--channels", required=True,
                    help="comma-separated, e.g. blog,social,email")
    sp.add_argument("--weekdays", default="mon,wed,fri")
    sp = sub.add_parser("abtest",
                        help="two-proportion z-test (file or counts)")
    sp.add_argument("file", nargs="?", default=None,
                    help="variant/visitors/conversions CSV/JSON")
    sp.add_argument("--a-visitors", type=int, default=None)
    sp.add_argument("--a-conversions", type=int, default=None)
    sp.add_argument("--b-visitors", type=int, default=None)
    sp.add_argument("--b-conversions", type=int, default=None)
    sp.add_argument("--alpha", type=float, default=0.05)
    sp = sub.add_parser("samplesize", help="A/B sample-size planner")
    sp.add_argument("--baseline-rate", type=float, required=True,
                    help="e.g. 0.05 for 5%%")
    sp.add_argument("--mde-relative", type=float, required=True,
                    help="relative lift to detect, e.g. 0.20 for 20%%")
    sp.add_argument("--alpha", type=float, default=0.05)
    sp.add_argument("--power", type=float, default=0.8)
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--budget", type=float, default=None)
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        if args.cmd == "plan":
            start = parse_date(args.start)
            if start is None:
                raise IngestError(f"bad --start date {args.start!r}")
            out = plan_calendar(
                start, args.weeks,
                [c.strip() for c in args.channels.split(",") if c.strip()],
                [w.strip() for w in args.weekdays.split(",") if w.strip()])
            print(json.dumps(out, indent=2, default=str))
            return 0
        if args.cmd == "samplesize":
            out = required_sample_size(args.baseline_rate,
                                       args.mde_relative,
                                       alpha=args.alpha, power=args.power)
            print(json.dumps(out, indent=2, default=str))
            return 0
        if args.cmd == "abtest":
            counts = (args.a_visitors, args.a_conversions,
                      args.b_visitors, args.b_conversions)
            if args.file:
                out = abtest_from_dataset(load_dataset(args.file),
                                          alpha=args.alpha)
            elif all(c is not None for c in counts):
                out = {"available": True,
                       **two_proportion_ztest(*counts, alpha=args.alpha)}
            else:
                raise IngestError(
                    "abtest needs a file or all of --a-visitors "
                    "--a-conversions --b-visitors --b-conversions")
            print(json.dumps(out, indent=2, default=str))
            return 0

        ds = load_dataset(args.file, map_override=args.map)
        if args.cmd == "analyze":
            out = analyze(ds, budget=args.budget)
        elif args.cmd == "metrics":
            out = campaign_summary(ds)
        elif args.cmd == "budget":
            out = recommend_budget(ds, args.budget,
                                   assumed_elasticity=args.elasticity,
                                   min_share=args.min_share,
                                   max_share=args.max_share)
        elif args.cmd == "funnel":
            out = funnel_report(ds)
        elif args.cmd == "calendar":
            ref = parse_date(args.today) if args.today else date.today()
            if ref is None:
                raise IngestError(f"bad --today date {args.today!r}")
            out = calendar_report(ds, today=ref)
        elif args.cmd == "report":
            report = analyze(ds, budget=args.budget)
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
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
