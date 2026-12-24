"""CLI: python3 -m dataeng <command> [register.json] [options]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable sections are reported, not errors), 2 usage/input
error with a clean `error: ...` on stderr. Definitions/logs only -
no database is ever connected to.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .freshness import freshness_check
from .pipelines import job_definitions, pipeline_register
from .registry import RegisterError, load_register, parse_ts
from .report import analyze, render_markdown
from .runs import run_log
from .safety import SecretRefused
from .schema import schema_changes
from .transforms import transform_catalog

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    reg = load_register(EXAMPLES / "synthetic_register.json")
    result = analyze(reg)
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                      "Erik's or any real system's pipeline records",
        "register_file": "examples/synthetic_register.json",
        **result,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="dataeng",
        description="Pipeline register, ETL definitions/run logs, schema "
                    "changes, freshness SLAs, transform catalog "
                    "(definitions and logs only; no live DB).")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="register JSON file")
        return sp

    add("analyze", "coverage + all sections")
    add("pipelines", "pipeline register")
    add("jobs", "ETL job definitions")
    sp = add("runs", "run log stats (success/fail, duration, rows)")
    sp.add_argument("--job", default=None, help="filter to one job")
    sp = add("schema", "schema change tracker")
    sp.add_argument("--table", default=None, help="filter to one table")
    sp = add("freshness", "freshness SLA breach check")
    sp.add_argument("--now", default=None,
                    help="ISO timestamp clock (default: register as_of, "
                         "else current UTC)")
    add("transforms", "transform catalog")
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")
    sub.add_parser("demo", help="run on the labeled synthetic register")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        reg = load_register(args.file)
        if args.cmd == "analyze":
            out = analyze(reg)
        elif args.cmd == "pipelines":
            out = {"coverage": reg.coverage(),
                   "pipelines": pipeline_register(reg)}
        elif args.cmd == "jobs":
            out = {"coverage": reg.coverage(), "jobs": job_definitions(reg)}
        elif args.cmd == "runs":
            out = run_log(reg, job=args.job)
        elif args.cmd == "schema":
            out = schema_changes(reg, table=args.table)
        elif args.cmd == "freshness":
            clock = None
            if args.now:
                clock = parse_ts(args.now)
                if clock is None:
                    raise RegisterError(
                        f"unparseable --now timestamp: {args.now}")
            out = freshness_check(reg, now=clock)
        elif args.cmd == "transforms":
            out = transform_catalog(reg)
        elif args.cmd == "report":
            report = analyze(reg)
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
    except (RegisterError, SecretRefused, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
