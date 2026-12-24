"""CLI: python3 -m errandsagent <command> [file] [--as-of YYYY-MM-DD]
JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable values are reported in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import ErrandsError, as_of_date, coverage, load_data, parse_date
from .core import *
from .report import render_markdown, summarize

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_FILE = "synthetic_errands.json"
DEMO_LABEL = "SYNTHETIC SAMPLE DATA - invented errands/shopping/appointments, not Erik's real list"

def _demo():
    data = load_data(EXAMPLES / DEMO_FILE)
    return {"demo": True, "data_label": DEMO_LABEL, **summarize(data, as_of_date(data))}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="errandsagent", description="Errand queue, shopping budget estimate, approval-gated appointment drafts (never auto-books) and recurring errands over a JSON file you supply.")
    sub = p.add_subparsers(dest="cmd", required=True)
    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="input JSON file")
        sp.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: file's as_of or today)")
        sp.add_argument("--window-days", type=int, default=30)
        return sp
    sp = add("summary", "everything: queue+shopping+appointments+recurring")
    sp = add("queue", "errand/task queue by priority + due")
    sp = add("shopping", "shopping list with budget estimate")
    sp = add("appointments", "appointment booking drafts (booked: false)")
    sp = add("recurring", "recurring errands")
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str)); return 0
        data = load_data(args.file); as_of = as_of_date(data, args.as_of); wd = args.window_days
        if args.cmd == "report":
            summary = summarize(data, as_of, wd)
            text = json.dumps(summary, indent=2, default=str) if args.format == "json" else render_markdown(summary)
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out, "format": args.format}))
            else: print(text)
            return 0
        cov = {"coverage": coverage(data, as_of)}
        if args.cmd == "summary": out = summarize(data, as_of, wd)
        elif args.cmd == "queue": out = {**cov, **queue_register(data, as_of, wd)}
        elif args.cmd == "shopping": out = {**cov, **shopping_register(data, as_of)}
        elif args.cmd == "appointments": out = {**cov, **appointments_register(data, as_of)}
        elif args.cmd == "recurring": out = {**cov, **recurring_register(data, as_of, wd)}
        else: p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ErrandsError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
