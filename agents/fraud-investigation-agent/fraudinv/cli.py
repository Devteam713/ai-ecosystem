"""CLI: python3 -m fraudinv <command> ...
Supplied transactions only (Erik's own accounts). JSON stdout, exit 0/2.
Referral output is a DRAFT and is never sent."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_rows
from .transactions import (anomaly_report, loss_quantification,
                           pattern_analysis, referral_packet)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    ds = load_rows(EXAMPLES / "synthetic_transactions.csv")
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real account's transactions",
            "analyze": anomaly_report(ds), "patterns": pattern_analysis(ds),
            "loss": loss_quantification(ds), "referral": referral_packet(ds)}

def main(argv=None):
    p = argparse.ArgumentParser(prog="fraudinv",
        description="Transaction anomaly heuristics over supplied data only.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, h in (("analyze", "anomaly flags (heuristics) CSV/JSON"),
                    ("patterns", "pattern analysis by party/channel/month"),
                    ("loss", "loss quantification from supplied amounts"),
                    ("referral", "referral packet DRAFT (never sent)")):
        sp = sub.add_parser(name, help=h); sp.add_argument("file")
        sp.add_argument("--threshold", type=float, default=10000.0)
        sp.add_argument("--velocity-count", type=int, default=5)
        sp.add_argument("--velocity-hours", type=float, default=24.0)
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        else:
            if args.threshold <= 0 or args.velocity_count < 2 or args.velocity_hours <= 0:
                raise IngestError("threshold/velocity parameters must be positive")
            ds = load_rows(args.file)
            kw = {"threshold": args.threshold,
                  "velocity_count": args.velocity_count,
                  "velocity_hours": args.velocity_hours}
            out = {"analyze": anomaly_report, "patterns": pattern_analysis,
                   "loss": loss_quantification,
                   "referral": referral_packet}[args.cmd](ds, **kw)
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
