"""CLI: python3 -m casemgmt <command> ...
Supplied data only (Erik's own matters). JSON stdout, exit 0/2."""
from __future__ import annotations
import argparse, json, sys
from datetime import date
from pathlib import Path
from .cases import case_register, deadlines
from .evidence import custody_log, evidence_register, verify_chain
from .ingest import IngestError, load_rows, parse_date

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEMO_TODAY = date(2026, 12, 24)

def _demo():
    cases = load_rows(EXAMPLES / "synthetic_cases.csv")
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real matter/evidence",
            "as_of": DEMO_TODAY.isoformat(),
            "cases": case_register(cases, today=DEMO_TODAY),
            "evidence": evidence_register(load_rows(EXAMPLES / "synthetic_evidence.csv")),
            "custody": custody_log(load_rows(EXAMPLES / "synthetic_custody.csv")),
            "deadlines": deadlines(cases, today=DEMO_TODAY)}

def main(argv=None):
    p = argparse.ArgumentParser(prog="casemgmt",
        description="Case/evidence/custody registers over supplied data only.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, h in (("cases", "investigation cases register CSV/JSON"),
                    ("evidence", "evidence register + SHA-256 hash chain"),
                    ("verify", "verify an exported evidence hash chain"),
                    ("custody", "chain-of-custody log CSV/JSON"),
                    ("deadlines", "deadlines with overdue flags")):
        sp = sub.add_parser(name, help=h); sp.add_argument("file")
        if name in ("cases", "deadlines"):
            sp.add_argument("--today", default=None,
                            help="as-of date YYYY-MM-DD (default: today)")
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        else:
            ds = load_rows(args.file)
            today = None
            if getattr(args, "today", None):
                today = parse_date(args.today)
                if today is None:
                    raise IngestError(f"unparseable --today: {args.today}")
            out = {"cases": lambda: case_register(ds, today=today),
                   "deadlines": lambda: deadlines(ds, today=today),
                   "evidence": lambda: evidence_register(ds),
                   "verify": lambda: verify_chain(ds),
                   "custody": lambda: custody_log(ds)}[args.cmd]()
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
