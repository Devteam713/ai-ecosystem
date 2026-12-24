"""CLI: python3 -m opspeople <command> [file] [options]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable metrics are reported in-band, not errors),
2 usage/input error with a clean `error: ...` on stderr.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .headcount import headcount_plan, org_cost_summary
from .ingest import IngestError, load_json, load_rows
from .inventory import inventory_analysis
from .pto import pto_conflicts
from .report import render_markdown
from .sop import create_run, sop_status
from .vendors import vendor_scorecard

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    inv = inventory_analysis(load_rows(EXAMPLES / "synthetic_inventory.csv"))
    ven = vendor_scorecard(load_rows(EXAMPLES / "synthetic_vendors.csv"))
    sop = sop_status(load_json(EXAMPLES / "synthetic_sop_runs.json"),
                     as_of="2027-01-10")
    hc = headcount_plan(load_rows(EXAMPLES / "synthetic_headcount.csv"),
                        budget=450000, horizon_months=12)
    pto = pto_conflicts(load_json(EXAMPLES / "synthetic_calendar.json"))
    org = org_cost_summary(load_rows(EXAMPLES / "synthetic_headcount.csv"),
                           load_rows(EXAMPLES / "synthetic_other_costs.csv"))
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real business's records",
        "inventory_summary": inv["summary"], "inventory_items": inv["items"],
        "vendor_ranking": ven["ranking"], "vendors": ven["vendors"],
        "sop_totals": sop["totals"],
        "sop_runs": [{k: r[k] for k in ("run_id", "sop", "completion_pct",
                                        "overdue_tasks")} for r in sop["runs"]],
        "headcount_totals": hc["totals"],
        "headcount_timeline": hc["timeline"],
        "pto_conflicts": pto["conflicts"],
        "pto_conflict_count": pto["conflict_count"],
        "org_departments": org["departments"], "org_totals": org["totals"],
    }


def _parse_min_coverage(text):
    if not text:
        return None
    out = {}
    for part in text.split(","):
        if "=" not in part:
            raise ValueError("--min-coverage expects team=number,...")
        team, num = part.rsplit("=", 1)
        out[team.strip()] = int(num)
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="opspeople",
        description="Operations + people planning math over CSV/JSON "
                    "files you supply. No HR/legal advice.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="CSV or JSON data file")
        return sp

    add("inventory", "reorder point, safety stock, EOQ, days of cover")
    add("vendors", "vendor scorecard (on-time / quality / fill)")
    sp = add("sop-status", "SOP checklist run completion tracking")
    sp.add_argument("--as-of", default=None,
                    help="YYYY-MM-DD for overdue checks")
    sp = add("sop-run", "create a checklist run from a template JSON")
    sp.add_argument("--start", required=True, help="start date YYYY-MM-DD")
    sp.add_argument("--run-id", default=None)
    sp = add("headcount", "headcount plan: roles, cost, timeline vs budget")
    sp.add_argument("--budget", type=float, default=None,
                    help="total budget over the horizon")
    sp.add_argument("--horizon-months", type=int, default=12)
    sp = add("pto", "PTO/coverage conflicts from calendar JSON")
    sp.add_argument("--min-coverage", default=None,
                    help="override, e.g. Operations=3,Support=2")
    sp = add("org", "org cost summary by department")
    sp.add_argument("--other-costs", default=None,
                    help="CSV/JSON with category + annual/monthly amount")
    sp = sub.add_parser("report", help="Markdown report from supplied files")
    sp.add_argument("--inventory", default=None)
    sp.add_argument("--vendors", default=None)
    sp.add_argument("--sop", default=None)
    sp.add_argument("--as-of", default=None)
    sp.add_argument("--headcount", default=None)
    sp.add_argument("--budget", type=float, default=None)
    sp.add_argument("--horizon-months", type=int, default=12)
    sp.add_argument("--pto", default=None)
    sp.add_argument("--org", default=None, help="headcount/employees file")
    sp.add_argument("--other-costs", default=None)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        if args.cmd == "report":
            sections = {
                "inventory": (inventory_analysis(load_rows(args.inventory))
                              if args.inventory else None),
                "vendors": (vendor_scorecard(load_rows(args.vendors))
                            if args.vendors else None),
                "sop": (sop_status(load_json(args.sop), as_of=args.as_of)
                        if args.sop else None),
                "headcount": (headcount_plan(
                    load_rows(args.headcount), budget=args.budget,
                    horizon_months=args.horizon_months)
                    if args.headcount else None),
                "pto": (pto_conflicts(load_json(args.pto))
                        if args.pto else None),
                "org": (org_cost_summary(
                    load_rows(args.org),
                    load_rows(args.other_costs) if args.other_costs else None)
                    if args.org else None),
            }
            text = (json.dumps(sections, indent=2, default=str)
                    if args.format == "json" else render_markdown(sections))
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out,
                                  "format": args.format}))
            else:
                print(text)
            return 0
        if args.cmd == "inventory":
            out = inventory_analysis(load_rows(args.file))
        elif args.cmd == "vendors":
            out = vendor_scorecard(load_rows(args.file))
        elif args.cmd == "sop-status":
            out = sop_status(load_json(args.file), as_of=args.as_of)
        elif args.cmd == "sop-run":
            out = create_run(load_json(args.file), start=args.start,
                             run_id=args.run_id)
        elif args.cmd == "headcount":
            out = headcount_plan(load_rows(args.file), budget=args.budget,
                                 horizon_months=args.horizon_months)
        elif args.cmd == "pto":
            out = pto_conflicts(load_json(args.file),
                                _parse_min_coverage(args.min_coverage))
        elif args.cmd == "org":
            out = org_cost_summary(
                load_rows(args.file),
                load_rows(args.other_costs) if args.other_costs else None)
        else:  # pragma: no cover
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
