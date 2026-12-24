
"""CLI: python3 -m referralagent <command> ...
JSON on stdout. Exit 0 ok, 2 input error. Payouts never sent."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_rows
from .core import register, commissions, payout_batch, fraud_flags
from .program import program_summary

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    ds = load_rows(EXAMPLES / "synthetic_referrals.csv")
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real program's records",
            "program": program_summary(EXAMPLES / "synthetic_program.json"),
            "register": register(ds),
            "commissions": commissions(ds, default_rate=0.10),
            "payout_batch": payout_batch(ds, default_rate=0.10),
            "fraud_flags": fraud_flags(ds, velocity_per_day=3)}

def main(argv=None):
    p = argparse.ArgumentParser(prog="referralagent",
        description="Referral/affiliate register, commissions, payout gate, fraud flags.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("program", help="program config JSON tracker")
    sp.add_argument("file")
    sp = sub.add_parser("register", help="partner/referral register")
    sp.add_argument("file")
    for name, h in (("commissions", "commission calculation"),
                    ("payouts", "payout batch (approval-gated, never sent)")):
        sp = sub.add_parser(name, help=h); sp.add_argument("file")
        sp.add_argument("--rate", type=float, default=None,
                        help="default commission rate, e.g. 0.10")
        sp.add_argument("--flat", type=float, default=None,
                        help="flat amount per eligible referral")
        if name == "payouts":
            sp.add_argument("--approved-by", default=None,
                            help="named human approver; still sends nothing")
            sp.add_argument("--min-payout", type=float, default=None)
    sp = sub.add_parser("fraud", help="fraud heuristic flags (masked identities)")
    sp.add_argument("file")
    sp.add_argument("--velocity-per-day", type=int, default=10)
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo": out = _demo()
        elif args.cmd == "program": out = program_summary(args.file)
        elif args.cmd == "register": out = register(load_rows(args.file))
        elif args.cmd == "commissions":
            out = commissions(load_rows(args.file), default_rate=args.rate,
                              flat=args.flat)
        elif args.cmd == "payouts":
            out = payout_batch(load_rows(args.file), default_rate=args.rate,
                               flat=args.flat, approved_by=args.approved_by,
                               min_payout=args.min_payout)
        elif args.cmd == "fraud":
            out = fraud_flags(load_rows(args.file),
                              velocity_per_day=args.velocity_per_day)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
