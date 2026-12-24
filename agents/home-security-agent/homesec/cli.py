"""CLI: python3 -m homesec <command> [file] [--as-of YYYY-MM-DD]
JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable values are reported in-band), 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import SecurityError, as_of_date, coverage, load_data, parse_date
from .core import *
from .report import render_markdown, summarize

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_FILE = "synthetic_security.json"
DEMO_LABEL = "SYNTHETIC SAMPLE DATA - invented home security register, not Erik's home"

def _demo():
    data = load_data(EXAMPLES / DEMO_FILE)
    return {"demo": True, "data_label": DEMO_LABEL, **summarize(data, as_of_date(data))}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="homesec", description="Physical security register, hardening checklist, incident log and maintenance reminders over a JSON file you supply. No camera access or feeds.")
    sub = p.add_subparsers(dest="cmd", required=True)
    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="input JSON file")
        sp.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: file's as_of or today)")
        sp.add_argument("--window-days", type=int, default=30)
        return sp
    sp = add("summary", "everything: inventory+checklist+incidents+maintenance")
    sp = add("inventory", "locks/cameras/lights/alarm inventory + status")
    sp = add("checklist", "hardening checklist runs + score")
    sp = add("incidents", "incident/observation log")
    sp = add("maintenance", "maintenance/battery reminders")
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
        elif args.cmd == "inventory": out = {**cov, **inventory_register(data, as_of, wd)}
        elif args.cmd == "checklist": out = {**cov, **checklist_register(data, as_of)}
        elif args.cmd == "incidents": out = {**cov, **incidents_register(data, as_of)}
        elif args.cmd == "maintenance": out = {**cov, **maintenance_register(data, as_of, wd)}
        else: p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str)); return 0
    except (SecurityError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
