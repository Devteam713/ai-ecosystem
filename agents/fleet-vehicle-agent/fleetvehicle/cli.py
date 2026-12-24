"""CLI: python3 -m fleetvehicle <command> [file] [--as-of YYYY-MM-DD]
JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable values are reported in-band), 2 usage/input error."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .costs import cost_of_ownership, repair_history
from .fuel import fuel_summary
from .ingest import FleetError, as_of_date, coverage, load_fleet
from .maintenance import maintenance_schedule
from .register import renewal_alerts, vehicle_register
from .report import render_markdown, summarize

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    data = load_fleet(EXAMPLES / "synthetic_fleet.json")
    as_of = as_of_date(data)
    summary = summarize(data, as_of)
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - invented vehicles, "
                          "not Erik's or any real fleet's records",
            **summary}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="fleetvehicle",
        description="Vehicle register, maintenance/fuel/renewal tracking "
                    "and cost of ownership over a JSON file you supply.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="fleet JSON file")
        sp.add_argument("--as-of", default=None,
                        help="YYYY-MM-DD (default: file's as_of or today)")
        sp.add_argument("--vehicle", default=None, help="one vehicle id")
        sp.add_argument("--window-days", type=int, default=30)
        sp.add_argument("--window-miles", type=float, default=500)
        return sp

    add("summary", "everything: register+maintenance+renewals+fuel+TCO")
    add("vehicles", "vehicle register (VIN/plate/policy masked)")
    sp = add("maintenance", "maintenance schedule by date and mileage")
    sp.add_argument("--alerts-only", action="store_true")
    add("fuel", "fuel log, MPG, fuel cost per mile")
    add("renewals", "insurance/registration overdue + due-soon alerts")
    add("repairs", "repair history + totals")
    add("costs", "total cost of ownership summary")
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
        data = load_fleet(args.file)
        as_of = as_of_date(data, args.as_of)
        vid, wd, wm = args.vehicle, args.window_days, args.window_miles
        if args.cmd == "summary":
            out = summarize(data, as_of, wd, wm, vid)
        elif args.cmd == "vehicles":
            out = {"coverage": coverage(data, as_of),
                   **vehicle_register(data, as_of, wd, vid)}
        elif args.cmd == "maintenance":
            out = {"coverage": coverage(data, as_of),
                   **maintenance_schedule(data, as_of, wd, wm, vid,
                                          alerts_only=args.alerts_only)}
        elif args.cmd == "fuel":
            out = {"coverage": coverage(data, as_of),
                   **fuel_summary(data, vid)}
        elif args.cmd == "renewals":
            out = {"coverage": coverage(data, as_of),
                   **renewal_alerts(data, as_of, wd, vid)}
        elif args.cmd == "repairs":
            out = {"coverage": coverage(data, as_of),
                   **repair_history(data, vid)}
        elif args.cmd == "costs":
            out = {"coverage": coverage(data, as_of),
                   **cost_of_ownership(data, vid)}
        elif args.cmd == "report":
            summary = summarize(data, as_of, wd, wm, vid)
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
    except (FleetError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
