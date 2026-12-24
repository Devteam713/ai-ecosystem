"""CLI: python3 -m qaagent <command>. JSON stdout. Exit 0 ok, 2 usage/input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .cases import add_case, plan_summary
from .coverage import coverage_report
from .flaky import flaky_report
from .regression import add_suite, record_run, suite_report
from .store import QAError, load_json, load_store, save_store
from .triage import triage
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
def _demo():
    store = load_store(EXAMPLES / "synthetic_qa_store.json")
    return {"demo": True, "data_label": "SYNTHETIC SAMPLE DATA - generated example, not Erik's or any real project's records",
      "plan": plan_summary(store["cases"]), "cases": store["cases"],
      "triage": triage(store["bugs"]),
      "coverage": coverage_report(load_json(EXAMPLES / "synthetic_coverage.json"), 80),
      "suites": suite_report(store),
      "flaky": flaky_report(load_json(EXAMPLES / "synthetic_run_history.json"))}
def main(argv=None):
    p = argparse.ArgumentParser(prog="qaagent", description="QA/testing over data you supply.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("add", help="add a test case to a store"); sp.add_argument("--store", required=True)
    sp.add_argument("--id", required=True); sp.add_argument("--title", required=True)
    sp.add_argument("--steps", default="", help="semicolon-separated steps"); sp.add_argument("--expected", default="unavailable")
    sp.add_argument("--priority", default="medium"); sp.add_argument("--status", default="not_run")
    sp = sub.add_parser("list", help="list cases + plan summary"); sp.add_argument("--store", required=True)
    sp = sub.add_parser("triage", help="rank bugs in JSON file/store"); sp.add_argument("file")
    sp = sub.add_parser("coverage", help="coverage report from JSON"); sp.add_argument("file"); sp.add_argument("--threshold", type=float, default=80)
    sp = sub.add_parser("flaky", help="flaky detection from run history JSON"); sp.add_argument("file")
    sp.add_argument("--threshold", type=float, default=0.2); sp.add_argument("--min-runs", type=int, default=3)
    sp = sub.add_parser("suites", help="regression suite registry"); sp.add_argument("--store", required=True)
    sp = sub.add_parser("add-suite"); sp.add_argument("--store", required=True); sp.add_argument("--name", required=True); sp.add_argument("--cases", default="", help="comma-separated case ids")
    sp = sub.add_parser("record-run"); sp.add_argument("--store", required=True); sp.add_argument("--suite", required=True)
    sp.add_argument("--passed", type=int, required=True); sp.add_argument("--failed", type=int, required=True); sp.add_argument("--date", default=None)
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "add":
            store = load_store(args.store)
            out = add_case(store, {"id": args.id, "title": args.title, "steps": args.steps, "expected": args.expected, "priority": args.priority, "status": args.status})
            save_store(args.store, store)
        elif args.cmd == "list":
            store = load_store(args.store); out = {"plan": plan_summary(store["cases"]), "cases": store["cases"]}
        elif args.cmd == "triage":
            data = load_json(args.file); out = triage(data.get("bugs", []) if isinstance(data, dict) else data)
        elif args.cmd == "coverage": out = coverage_report(load_json(args.file), args.threshold)
        elif args.cmd == "flaky": out = flaky_report(load_json(args.file), args.threshold, args.min_runs)
        elif args.cmd == "suites": out = suite_report(load_store(args.store))
        elif args.cmd == "add-suite":
            store = load_store(args.store); out = add_suite(store, {"name": args.name, "cases": [c.strip() for c in args.cases.split(",") if c.strip()]}); save_store(args.store, store)
        elif args.cmd == "record-run":
            store = load_store(args.store); out = record_run(store, args.suite, args.passed, args.failed, args.date); save_store(args.store, store)
        print(json.dumps(out, indent=2, default=str)); return 0
    except QAError as e:
        print(f"error: {e}", file=sys.stderr); return 2
