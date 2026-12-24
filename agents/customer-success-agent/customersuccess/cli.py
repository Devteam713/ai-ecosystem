"""CLI: python3 -m customersuccess <command> [file]. JSON stdout; exit 0 ok, 2 error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (health_score, load_accounts, onboarding_status,
                   playbook_tasks, portfolio_summary, qbr_brief, renewal_risk)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
def _find(accounts, name):
    for a in accounts:
        if name in (a.get("name"), a.get("id")): return a
    raise ValueError(f"account not found: {name}")
def main(argv=None):
    p = argparse.ArgumentParser(prog="customersuccess")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("summary","health","onboarding","renewals","playbook","qbr"):
        sp = sub.add_parser(name); sp.add_argument("file")
        sp.add_argument("--as-of", default=None); sp.add_argument("--account", default=None)
        sp.add_argument("--within-days", type=int, default=90)
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            accts = load_accounts(EXAMPLES/"synthetic_accounts.json"); ao = "2026-01-01"
            out = {"demo": True, "data_label": "SYNTHETIC SAMPLE DATA - invented accounts, not real customers",
                   "as_of": ao, "summary": portfolio_summary(accts, ao),
                   "health": [health_score(a, ao) for a in accts],
                   "onboarding": [onboarding_status(a, ao) for a in accts],
                   "renewals": renewal_risk(accts, 90, ao),
                   "playbook": playbook_tasks(accts, ao),
                   "qbr_example": qbr_brief(accts[0], ao)}
        else:
            accts = load_accounts(args.file)
            sel = [_find(accts, args.account)] if args.account else accts
            out = {"summary": lambda: portfolio_summary(accts, args.as_of),
                   "health": lambda: [health_score(a, args.as_of) for a in sel],
                   "onboarding": lambda: [onboarding_status(a, args.as_of) for a in sel],
                   "renewals": lambda: renewal_risk(accts, args.within_days, args.as_of),
                   "playbook": lambda: playbook_tasks(accts, args.as_of),
                   "qbr": lambda: qbr_brief(sel[0], args.as_of)}[args.cmd]()
    except Exception as e:
        print(json.dumps({"error": str(e)})); return 2
    print(json.dumps(out, indent=2)); return 0
if __name__ == "__main__": raise SystemExit(main())
