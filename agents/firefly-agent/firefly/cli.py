"""Firefly CLI: python3 -m firefly brief|accounts|spending|recurring|due"""
from __future__ import annotations

import argparse
import sys

from .analysis import analyze, account_label
from .plaid_data import PlaidError, default_runner, fetch_snapshot
from .report import _m, render_brief


def main(argv=None, runner=default_runner) -> int:
    p = argparse.ArgumentParser(prog="firefly", description="Firefly AI CFO (read-only)")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("brief", "accounts", "spending", "recurring", "due"):
        sp = sub.add_parser(name)
        sp.add_argument("--days", type=int, default=90)
    args = p.parse_args(argv)
    try:
        snap = fetch_snapshot(runner=runner, days=args.days)
    except PlaidError as e:
        print(f"Firefly: {e}", file=sys.stderr)
        return 1
    a = analyze(snap)
    if args.cmd == "brief":
        print(render_brief(snap, a), end="")
    elif args.cmd == "accounts":
        for row in a["net_worth"]["accounts"]:
            print(f"{row['account']}: {_m(row['balance'])}")
        print(f"Net worth (linked only): {_m(a['net_worth']['net_worth'])}")
    elif args.cmd == "spending":
        s = a["spending"]
        print(f"Spending {snap.start_date} to {snap.end_date}: out {_m(s['total_out'])}, "
              f"in {_m(s['total_in'])}, net {_m(s['net'])}")
        for cat, amt in s["by_category"]:
            print(f"  {cat}: {_m(amt)}")
    elif args.cmd == "recurring":
        r = a["recurring"]
        print(f"Active recurring bills: {_m(r['monthly_bills'])}/mo; "
              f"income {_m(r['monthly_income'])}/mo")
        for row in r["bills"]:
            print(f"  {row['name']}: {_m(row['monthly'])}/mo")
    elif args.cmd == "due":
        if not a["due"]:
            print("No liability due dates reported in next 45 days.")
        for d in a["due"]:
            print(f"{d['kind']} due {d['due']}: minimum {_m(d['minimum'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
