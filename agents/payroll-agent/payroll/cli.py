"""CLI: python3 -m payroll <command> ...  JSON on stdout.
Exit 0 ok (unavailable in-band), 2 usage/input error (incl. refused PII)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (finalize_run, load_json, pay_register, pay_schedule,
                   payroll_run)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo() -> dict:
    data = load_json(EXAMPLES / "synthetic_payroll.json")
    return {"demo": True, "data_label": data["_label"],
            "register": pay_register(data), "run": payroll_run(data),
            "schedule_biweekly_from_2026-01-16":
                pay_schedule("biweekly", "2026-01-16", 4),
            "finalize_without_approval": {
                k: finalize_run(data)[k]
                for k in ("status", "finalized", "payments_sent", "gate")}}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="payroll",
        description="Masked pay register + gross-to-net from user-supplied "
                    "rates only. No tax law built in; no payments sent.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("register", "run", "summary"):
        s = sub.add_parser(name); s.add_argument("file")
    s = sub.add_parser("schedule")
    s.add_argument("--frequency", required=True)
    s.add_argument("--first-pay-date", required=True)
    s.add_argument("--count", type=int, default=6)
    s = sub.add_parser("finalize"); s.add_argument("file")
    s.add_argument("--approve", action="store_true",
                   help="explicit approval to finalize figures")
    s.add_argument("--approved-by", help="approver name (required to finalize)")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            out = _demo()
        elif a.cmd == "schedule":
            out = pay_schedule(a.frequency, a.first_pay_date, a.count)
        else:
            data = load_json(a.file)
            label = data.get("_label") if isinstance(data, dict) else None
            if a.cmd == "register":
                out = pay_register(data)
            elif a.cmd == "run":
                out = payroll_run(data)
            elif a.cmd == "summary":
                run = payroll_run(data)
                out = {"pay_period": run["pay_period"], "status": run["status"],
                       "employee_count": run["employee_count"],
                       "summary": run["summary"],
                       "payments_sent": False}
            else:
                out = finalize_run(data, approved=a.approve,
                                   approved_by=a.approved_by)
            if label:
                out["data_label"] = label
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__":
    raise SystemExit(main())
