"""CLI: python3 -m detection_validation <command> ...

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable items reported in-band), 2 usage/input error with a
clean `error: ...` on stderr. Executes nothing; supplied data only.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .register import RegisterError, append_record, load_register
from .report import analyze, render_markdown
from .safety import SafetyError

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_AS_OF = date(2026, 12, 24)  # fixed so the synthetic demo is stable


def _analyze(args):
    reg = load_register(args.file, results_path=getattr(args, "results", None))
    as_of = date.fromisoformat(args.as_of) if getattr(args, "as_of", None) else None
    return analyze(reg, as_of=as_of,
                   default_interval_days=getattr(args, "interval_days", 90) or 90)


def _demo():
    reg = load_register(EXAMPLES / "synthetic_cases.json",
                        results_path=EXAMPLES / "synthetic_results.json")
    result = analyze(reg, as_of=DEMO_AS_OF)
    return {"demo": True, "as_of": DEMO_AS_OF.isoformat(), **result}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="detection_validation",
        description="Purple-team detection validation over supplied "
                    "records (defensive/authorized-only; executes "
                    "nothing, no scanning, no payloads).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample, end to end")

    def add(name, help_text, schedule=False):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="register JSON/CSV of test cases")
        sp.add_argument("--results", default=None,
                        help="supplied observed-results JSON/CSV")
        if schedule:
            sp.add_argument("--as-of", default=None, help="YYYY-MM-DD")
            sp.add_argument("--interval-days", type=int, default=90,
                            help="default retest interval (default 90)")
        return sp

    add("register", "validated register + coverage + refused rows")
    add("coverage", "coverage summary (tested/detected/TTD)")
    add("gaps", "gap scoring by tactic and technique")
    add("schedule", "retest due dates / overdue flags", schedule=True)
    add("analyze", "everything, JSON", schedule=True)
    sp = add("report", "Markdown report (or --format json)", schedule=True)
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None, help="write report to this file")

    sp = sub.add_parser("add-case", help="append a case (authorization "
                                         "reference required)")
    sp.add_argument("--register", required=True)
    sp.add_argument("--id", required=True, dest="case_id")
    sp.add_argument("--technique", required=True, dest="technique_id",
                    help="ATT&CK technique, e.g. T1059.001")
    sp.add_argument("--authorization-ref", required=True,
                    help="scope/approval reference for Erik's own or "
                         "registered target")
    sp.add_argument("--title", default=None)
    sp.add_argument("--tactic", default=None)
    sp.add_argument("--expected-telemetry", default=None)
    sp.add_argument("--expected-alert", default=None)
    sp.add_argument("--safety-notes", default=None)
    sp.add_argument("--platform", default=None)
    sp.add_argument("--target-scope", default=None)
    sp.add_argument("--owner", default=None)
    sp.add_argument("--interval-days", type=int, default=None,
                    dest="retest_interval_days")

    sp = sub.add_parser("record-result",
                        help="record a supplied observed result")
    sp.add_argument("--register", required=True)
    sp.add_argument("--case-id", required=True)
    sp.add_argument("--outcome", required=True,
                    choices=["detected", "partial", "missed"])
    sp.add_argument("--date", default=None, dest="run_date",
                    help="YYYY-MM-DD the operator ran/observed it")
    sp.add_argument("--ttd-minutes", type=float, default=None,
                    dest="time_to_detect_minutes")
    sp.add_argument("--observer", default=None)
    sp.add_argument("--alert-ref", default=None)
    sp.add_argument("--notes", default=None)

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
        elif args.cmd == "add-case":
            record = {k: getattr(args, k) for k in
                      ("case_id", "technique_id", "authorization_ref",
                       "title", "tactic", "expected_telemetry",
                       "expected_alert", "safety_notes", "platform",
                       "target_scope", "owner", "retest_interval_days")}
            print(json.dumps(append_record(args.register, "case", record),
                             indent=2, default=str))
        elif args.cmd == "record-result":
            if args.run_date:
                date.fromisoformat(args.run_date)
            record = {k: getattr(args, k) for k in
                      ("case_id", "outcome", "run_date",
                       "time_to_detect_minutes", "observer", "alert_ref",
                       "notes")}
            print(json.dumps(append_record(args.register, "result", record),
                             indent=2, default=str))
        else:
            result = _analyze(args)
            if args.cmd == "register":
                out = {k: result[k] for k in
                       ("boundary", "data_label", "coverage",
                        "invalid_cases", "invalid_results",
                        "unmatched_result_case_ids", "register")}
                print(json.dumps(out, indent=2, default=str))
            elif args.cmd == "coverage":
                print(json.dumps({"data_label": result["data_label"],
                                  **result["summary"]},
                                 indent=2, default=str))
            elif args.cmd == "gaps":
                print(json.dumps({"data_label": result["data_label"],
                                  **result["gaps"]}, indent=2, default=str))
            elif args.cmd == "schedule":
                print(json.dumps({"data_label": result["data_label"],
                                  **result["schedule"]},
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
    except (RegisterError, SafetyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0
