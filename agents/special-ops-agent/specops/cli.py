"""CLI: python3 -m specops <command> ...

JSON on stdout. Exit codes: 0 ok (unavailable results reported in-band),
2 usage/input error with a clean `error: ...` on stderr.
Defensive only: operator-supplied data about Erik's own assets; nothing
here scans, probes, or connects to anything.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .assets import register_from_file
from .hardening import DEFAULT_CHECKLIST, run_from_file
from .incident import summarize_from_file
from .intel import summary_from_file
from .io_utils import InputError
from .sentenial import summarize_reports
from .tabletop import run_from_files

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = "2026-12-24"  # fixed so demo numbers are reproducible


def _demo() -> dict:
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated examples, not "
                      "Erik's real assets, incidents, intel, or "
                      "Sentenial-X output",
        "as_of": DEMO_AS_OF,
        "assets": register_from_file(EXAMPLES / "synthetic_assets.csv"),
        "hardening": run_from_file(EXAMPLES / "synthetic_hardening.json",
                                   as_of=DEMO_AS_OF),
        "incidents": summarize_from_file(
            EXAMPLES / "synthetic_incidents.json"),
        "intel": summary_from_file(EXAMPLES / "synthetic_intel.csv",
                                   as_of=DEMO_AS_OF),
        "tabletop": run_from_files(EXAMPLES / "synthetic_tabletop.json"),
        "sentenial": summarize_reports(
            EXAMPLES / "synthetic_sentenial_reports"),
        "sentenial_missing_dir_example": summarize_reports(
            EXAMPLES / "does-not-exist"),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="specops",
        description="Defensive special-ops agent for Erik's own assets: "
                    "inventory/exposure, hardening, IR tracking, intel "
                    "log, tabletop scoring, Sentenial-X report summary. "
                    "Authorized targets only; no scanning or offensive "
                    "tooling.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run on the labeled synthetic examples")
    sp = sub.add_parser("assets", help="asset inventory + exposure register")
    sp.add_argument("file", help="assets CSV/JSON")
    sp = sub.add_parser("hardening", help="score a hardening checklist run")
    sp.add_argument("file", help="checklist JSON/CSV with pass/fail/na")
    sp.add_argument("--as-of", default=None, help="YYYY-MM-DD (default today)")
    sub.add_parser("checklist-template",
                   help="print the CIS-style template (not official CIS)")
    sp = sub.add_parser("incident", help="IR playbook tracker summary")
    sp.add_argument("file", help="incidents JSON")
    sp = sub.add_parser("intel", help="threat intel log + staleness")
    sp.add_argument("file", help="indicators CSV/JSON from supplied sources")
    sp.add_argument("--as-of", default=None, help="YYYY-MM-DD (default today)")
    sp = sub.add_parser("tabletop", help="score a tabletop exercise")
    sp.add_argument("scenario", help="scenario JSON with injects/rubric")
    sp.add_argument("--decisions", default=None,
                    help="decisions JSON (or embed 'decisions' in scenario)")
    sp = sub.add_parser("sentenial",
                        help="summarize supplied Sentenial-X report files")
    sp.add_argument("directory", help="directory of exported report JSON/MD")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "assets":
            out = register_from_file(args.file)
        elif args.cmd == "hardening":
            out = run_from_file(args.file, as_of=args.as_of)
        elif args.cmd == "checklist-template":
            out = {"note": "CIS-style template, not an official CIS "
                           "Benchmark; add result/due_date/owner per item",
                   "items": DEFAULT_CHECKLIST}
        elif args.cmd == "incident":
            out = summarize_from_file(args.file)
        elif args.cmd == "intel":
            out = summary_from_file(args.file, as_of=args.as_of)
        elif args.cmd == "tabletop":
            out = run_from_files(args.scenario, args.decisions)
        elif args.cmd == "sentenial":
            out = summarize_reports(args.directory)
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (InputError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
