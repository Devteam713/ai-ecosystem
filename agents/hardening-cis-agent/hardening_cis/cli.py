"""CLI: python3 -m hardening_cis <command> ...

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable items are reported in-band, not errors), 2 usage /
input error with a clean `error: ...` on stderr.

Defensive, authorized-target only: every command analyzes files the
operator supplies. Nothing here checks, scans, or changes any host.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .catalog import catalog as catalog_view
from .ingest import IngestError, load_results
from .report import analyze, render_markdown
from .scoring import dedupe
from .trend import trend as trend_view

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    ds = load_results(EXAMPLES / "synthetic_results.json")
    baseline = load_results(EXAMPLES / "synthetic_results_baseline.json")
    result = analyze(ds, baseline_ds=baseline)
    return {
        "demo": True,
        "data_label": result["data_label"],
        "boundary": result["boundary"],
        "coverage": result["coverage"],
        "intake": result["intake"],
        "scores": result["scores"],
        "remediation_backlog": result["remediation_backlog"],
        "trend": result["trend"],
        "catalog_control_count": catalog_view()["control_count"],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="hardening_cis",
        description="Defensive hardening scoring over supplied "
                    "config-check results (authorized targets only; "
                    "applies no changes, runs no checks).")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="labeled synthetic sample, end to end")
    sp = sub.add_parser("catalog", help="built-in paraphrased control catalog")
    sp.add_argument("--category", default=None)
    sp.add_argument("--severity", default=None,
                    choices=["critical", "high", "medium", "low"])

    def add(name, help_text, baseline=False):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="config-check results JSON/CSV")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. host=box,control_id=ref")
        if baseline:
            sp.add_argument("--baseline", default=None,
                            help="earlier snapshot JSON/CSV for trend")
        return sp

    add("intake", "coverage + deduped register")
    add("score", "hardening scores per host/category")
    add("backlog", "prioritized remediation backlog from supplied fails")
    add("analyze", "everything, JSON", baseline=True)
    sp = add("report", "Markdown report (or --format json)", baseline=True)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sp = sub.add_parser("trend", help="trend between two supplied snapshots")
    sp.add_argument("baseline", help="earlier snapshot JSON/CSV")
    sp.add_argument("current", help="later snapshot JSON/CSV")
    sp.add_argument("--map", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
        elif args.cmd == "catalog":
            print(json.dumps(catalog_view(args.category, args.severity),
                             indent=2))
        elif args.cmd == "trend":
            base = load_results(args.baseline, map_override=args.map)
            cur = load_results(args.current, map_override=args.map)
            out = {
                "data_label": ("SYNTHETIC SAMPLE DATA"
                               if base.synthetic or cur.synthetic
                               else "user-supplied config-check results"),
                "baseline_coverage": base.coverage,
                "current_coverage": cur.coverage,
                "trend": trend_view(dedupe(base.rows)["register"],
                                    dedupe(cur.rows)["register"]),
            }
            print(json.dumps(out, indent=2, default=str))
        else:
            ds = load_results(args.file, map_override=args.map)
            baseline = (load_results(args.baseline)
                        if getattr(args, "baseline", None) else None)
            result = analyze(ds, baseline_ds=baseline)
            if args.cmd == "intake":
                out = {k: result[k] for k in
                       ("boundary", "data_label", "coverage", "intake",
                        "register")}
                print(json.dumps(out, indent=2, default=str))
            elif args.cmd == "score":
                print(json.dumps({"data_label": result["data_label"],
                                  **result["scores"]},
                                 indent=2, default=str))
            elif args.cmd == "backlog":
                print(json.dumps({"data_label": result["data_label"],
                                  **result["remediation_backlog"]},
                                 indent=2, default=str))
            elif args.cmd == "analyze":
                print(json.dumps(result, indent=2, default=str))
            elif args.cmd == "report":
                text = (json.dumps(result, indent=2, default=str)
                        if args.format == "json"
                        else render_markdown(result))
                if args.out:
                    Path(args.out).write_text(text + "\n", encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format,
                                      "data_label": result["data_label"]}))
                else:
                    print(text)
    except (IngestError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0
