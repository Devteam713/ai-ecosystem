"""CLI: python3 -m attack_surface <command> ...

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable items are reported in-band, not errors), 2 usage /
input error with a clean `error: ...` on stderr.

Defensive/authorized-only: every command analyzes asset/domain/cert
records the operator supplies. Nothing here resolves DNS, scans, probes,
or touches a network.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .diff import diff_snapshots
from .ingest import IngestError, load_assets
from .inventory import inventory, priority_queue
from .report import analyze, render_markdown
from .risks import risk_report

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = date(2026, 12, 24)  # fixed so the synthetic demo is stable


def _as_of(args):
    return date.fromisoformat(args.as_of) if getattr(args, "as_of", None) \
        else date.today()


def _demo() -> dict:
    ds = load_assets(EXAMPLES / "synthetic_assets.json")
    result = analyze(ds, DEMO_AS_OF)
    newer = load_assets(EXAMPLES / "synthetic_assets_snapshot2.json")
    return {
        "demo": True,
        "data_label": result["data_label"],
        "boundary": result["boundary"],
        "as_of": DEMO_AS_OF.isoformat(),
        "coverage": result["coverage"],
        "inventory": result["inventory"],
        "risks": result["risks"],
        "priority_queue_top": result["priority_queue"]["queue"][:5],
        "snapshot_diff": diff_snapshots(ds["assets"], newer["assets"]),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="attack_surface",
        description="Exposure inventory over supplied asset/domain/cert "
                    "records (defensive/authorized-only; no DNS, no "
                    "scanning, no network).")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="labeled synthetic sample, end to end")

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="asset records JSON/CSV (supplied)")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. asset=hostname")
        sp.add_argument("--as-of", default=None,
                        help="YYYY-MM-DD (default: today)")
        return sp

    add("inventory", "exposure inventory summary")
    add("risks", "takeover-risk heuristic + cert expiry flags")
    add("queue", "prioritization queue")
    add("analyze", "everything, JSON")
    sp = add("report", "Markdown report (or --format json)")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sp = sub.add_parser("diff", help="diff two supplied snapshots")
    sp.add_argument("old", help="older snapshot JSON/CSV")
    sp.add_argument("new", help="newer snapshot JSON/CSV")
    sp.add_argument("--map", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
        elif args.cmd == "diff":
            old = load_assets(args.old, map_override=args.map)
            new = load_assets(args.new, map_override=args.map)
            print(json.dumps({
                "old_label": old["data_label"],
                "new_label": new["data_label"],
                **diff_snapshots(old["assets"], new["assets"])},
                indent=2, default=str))
        else:
            ds = load_assets(args.file, map_override=args.map)
            as_of = _as_of(args)
            if args.cmd == "inventory":
                print(json.dumps({"data_label": ds["data_label"],
                                  "coverage": ds["coverage"],
                                  **inventory(ds["assets"], as_of)},
                                 indent=2, default=str))
            elif args.cmd == "risks":
                print(json.dumps({"data_label": ds["data_label"],
                                  **risk_report(ds["assets"], as_of)},
                                 indent=2, default=str))
            elif args.cmd == "queue":
                print(json.dumps({"data_label": ds["data_label"],
                                  **priority_queue(ds["assets"], as_of)},
                                 indent=2, default=str))
            elif args.cmd == "analyze":
                print(json.dumps(analyze(ds, as_of), indent=2,
                                 default=str))
            elif args.cmd == "report":
                result = analyze(ds, as_of)
                text = (json.dumps(result, indent=2, default=str)
                        if args.format == "json"
                        else render_markdown(result))
                if args.out:
                    Path(args.out).write_text(text + "\n",
                                              encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format,
                                      "data_label": result["data_label"]}))
                else:
                    print(text)
    except (IngestError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0
