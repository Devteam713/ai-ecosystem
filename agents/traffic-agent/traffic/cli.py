"""CLI: python3 -m traffic <command> [file] [--map field=column,...]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable metrics are reported, not errors), 2 usage/input error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .anomalies import daily_anomalies
from .attribution import attribution
from .bots import bot_report
from .funnel import funnel
from .ingest import IngestError, load_dataset
from .metrics import compute_metrics, page_breakdowns, source_breakdowns
from .patterns import patterns
from .report import analyze, render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_STEPS = ["/", "/pricing", "/signup", "/thank-you"]


def _demo() -> dict:
    ds = load_dataset(EXAMPLES / "synthetic_traffic.csv")
    result = analyze(ds, funnel_steps=DEMO_STEPS)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real site's traffic",
        "file": "examples/synthetic_traffic.csv",
        "coverage": result["coverage"],
        "metrics": result["metrics"],
        "metrics_excluding_flagged_bots": compute_metrics(ds, exclude_bots=True),
        "sources": result["sources"],
        "pages": result["pages"],
        "attribution": result["attribution"],
        "patterns": {k: v for k, v in result["patterns"].items()
                     if k != "by_hour"},
        "peak_hour": result["patterns"].get("peak_hour"),
        "anomalies": result["anomalies"],
        "bots": result["bots"],
        "funnel": result["funnel"],
        "funnel_steps": DEMO_STEPS,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="traffic",
        description="Web traffic analytics over CSV/JSON logs you supply. "
                    "No live feed; road traffic is a connector gate.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="CSV or JSON log file")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. "
                             "timestamp=when,page=path,visitor_id=uid")
        sp.add_argument("--exclude-bots", action="store_true",
                        help="drop heuristic-flagged bot hits first")
        return sp

    sp = add("analyze", "coverage + metrics + sources + pages + "
                        "attribution + patterns + anomalies + bots + funnel")
    sp.add_argument("--steps", default=None,
                    help="funnel steps, comma-separated pages/events")
    sp.add_argument("--top", type=int, default=20)
    add("metrics", "sessions, bounce, conversion, visitors")
    sp = add("sources", "source/medium/campaign breakdowns")
    sp.add_argument("--top", type=int, default=20)
    sp = add("pages", "top/landing/exit pages + top referrers")
    sp.add_argument("--top", type=int, default=20)
    add("attribution", "first-touch vs last-touch campaign attribution")
    add("patterns", "hourly/weekday/daily patterns")
    sp = add("anomalies", "daily spikes/drops (z-score + IQR)")
    sp.add_argument("--z-threshold", type=float, default=2.5)
    add("bots", "bot-filter heuristic report (labeled, not proof)")
    sp = add("funnel", "ordered funnel over named steps")
    sp.add_argument("--steps", required=True,
                    help="comma-separated pages/events, e.g. /,/pricing,/signup")
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--steps", default=None)
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic example log")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        ds = load_dataset(args.file, map_override=args.map)
        xb = args.exclude_bots
        steps = ([s for s in args.steps.split(",") if s.strip()]
                 if getattr(args, "steps", None) else None)
        if args.cmd == "analyze":
            out = analyze(ds, exclude_bots=xb, funnel_steps=steps,
                          top=args.top)
        elif args.cmd == "metrics":
            out = {"coverage": ds.coverage(),
                   "metrics": compute_metrics(ds, exclude_bots=xb)}
        elif args.cmd == "sources":
            out = source_breakdowns(ds, exclude_bots=xb, top=args.top)
        elif args.cmd == "pages":
            out = page_breakdowns(ds, exclude_bots=xb, top=args.top)
        elif args.cmd == "attribution":
            out = attribution(ds, exclude_bots=xb)
        elif args.cmd == "patterns":
            out = patterns(ds, exclude_bots=xb)
        elif args.cmd == "anomalies":
            out = daily_anomalies(ds, exclude_bots=xb,
                                  z_threshold=args.z_threshold)
        elif args.cmd == "bots":
            out = bot_report(ds)
        elif args.cmd == "funnel":
            out = funnel(ds, steps=steps, exclude_bots=xb)
        elif args.cmd == "report":
            report = analyze(ds, exclude_bots=xb, funnel_steps=steps)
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
