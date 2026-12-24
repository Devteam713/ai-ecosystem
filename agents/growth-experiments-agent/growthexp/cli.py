
"""CLI: python3 -m growthexp <command> ...
JSON on stdout. Exit 0 ok (unavailable reported in-band), 2 input error."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_rows
from .scoring import backlog, ice_score
from .stats import significance, sample_size
from .logbook import results_log, learnings_register

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    ds = load_rows(EXAMPLES / "synthetic_experiments.csv")
    return {"demo": True,
            "data_label": "SYNTHETIC SAMPLE DATA - generated example, not "
                          "Erik's or any real business's records",
            "backlog": backlog(ds), "results": results_log(ds),
            "learnings": learnings_register(ds)}

def main(argv=None):
    p = argparse.ArgumentParser(prog="growthexp",
                                description="Growth experiments backlog, ICE, significance.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_text in (("backlog", "ICE-ranked backlog from CSV/JSON"),
                            ("results", "hypothesis/results log + significance"),
                            ("learnings", "learnings register")):
        sp = sub.add_parser(name, help=help_text); sp.add_argument("file")
        if name == "backlog":
            sp.add_argument("--status", default=None)
        if name == "results":
            sp.add_argument("--alpha", type=float, default=0.05)
    sp = sub.add_parser("score", help="ICE score for one idea")
    sp.add_argument("--impact", type=float, required=True)
    sp.add_argument("--confidence", type=float, required=True)
    sp.add_argument("--ease", type=float, required=True)
    sp = sub.add_parser("significance", help="two-proportion z-test")
    sp.add_argument("--control-conv", type=float, required=True)
    sp.add_argument("--control-n", type=float, required=True)
    sp.add_argument("--variant-conv", type=float, required=True)
    sp.add_argument("--variant-n", type=float, required=True)
    sp.add_argument("--alpha", type=float, default=0.05)
    sp = sub.add_parser("sample-size", help="visitors per group for an MDE")
    sp.add_argument("--baseline", type=float, required=True, help="proportion, e.g. 0.10")
    sp.add_argument("--mde", type=float, required=True, help="relative, e.g. 0.10")
    sp.add_argument("--alpha", type=float, default=0.05)
    sp.add_argument("--power", type=float, default=0.8)
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd == "score":
            out = ice_score(args.impact, args.confidence, args.ease)
        elif args.cmd == "significance":
            out = significance(args.control_conv, args.control_n,
                               args.variant_conv, args.variant_n, alpha=args.alpha)
        elif args.cmd == "sample-size":
            out = sample_size(args.baseline, args.mde, alpha=args.alpha, power=args.power)
        elif args.cmd == "backlog":
            out = backlog(load_rows(args.file), status=args.status)
        elif args.cmd == "results":
            out = results_log(load_rows(args.file), alpha=args.alpha)
        elif args.cmd == "learnings":
            out = learnings_register(load_rows(args.file))
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
