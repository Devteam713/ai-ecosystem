"""CLI: python3 -m marketstructure <command> [file] [options]
JSON on stdout except report (Markdown default). Exit 0 ok (unavailable
metrics reported in-band), 2 usage/input error. Paper/education only."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import IngestError, load_dataset
from .report import render_markdown
from .structure import analyze, atr_context, breaks, levels, regime, swings

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _demo():
    ds = load_dataset(EXAMPLES / "synthetic_ohlcv.csv")
    r = analyze(ds)
    return {"demo": True, "data_label": r["coverage"]["data_label"],
            "file": "examples/synthetic_ohlcv.csv", **r}

def main(argv=None):
    p = argparse.ArgumentParser(prog="marketstructure",
        description="Market structure over supplied OHLCV CSV (paper/education).")
    sub = p.add_subparsers(dest="cmd", required=True)
    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="OHLCV CSV (or JSON) file")
        sp.add_argument("--map", default=None, help="e.g. close=last_px,date=when")
        return sp
    sp = add("analyze", "coverage + regime + ATR + swings + levels + breaks")
    sp.add_argument("--k", type=int, default=2)
    sp.add_argument("--tolerance-pct", type=float, default=0.5)
    sp.add_argument("--atr-period", type=int, default=14)
    sp.add_argument("--fast", type=int, default=20)
    sp.add_argument("--slow", type=int, default=50)
    sp = add("swings", "fractal swing highs/lows"); sp.add_argument("--k", type=int, default=2)
    sp = add("levels", "derived support/resistance zones")
    sp.add_argument("--k", type=int, default=2)
    sp.add_argument("--tolerance-pct", type=float, default=0.5)
    sp = add("regime", "trend/range/transition classification")
    sp.add_argument("--fast", type=int, default=20); sp.add_argument("--slow", type=int, default=50)
    sp = add("atr", "Wilder ATR + vol context"); sp.add_argument("--period", type=int, default=14)
    sp = add("breaks", "structure-break flags"); sp.add_argument("--k", type=int, default=2)
    sp = add("report", "full report as Markdown or JSON")
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sp.add_argument("--out", default=None)
    sub.add_parser("demo", help="run on labeled synthetic example data")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str)); return 0
        ds = load_dataset(args.file, map_override=args.map)
        if args.cmd == "analyze":
            out = analyze(ds, k=args.k, tolerance_pct=args.tolerance_pct,
                          atr_period=args.atr_period, fast=args.fast, slow=args.slow)
        elif args.cmd == "swings":
            out = {"coverage": ds.coverage(), "swings": swings(ds, args.k)}
        elif args.cmd == "levels":
            out = {"coverage": ds.coverage(), "derived_levels": levels(ds, args.k, args.tolerance_pct)}
        elif args.cmd == "regime":
            out = {"coverage": ds.coverage(), "regime": regime(ds, args.fast, args.slow)}
        elif args.cmd == "atr":
            out = {"coverage": ds.coverage(), "atr_vol_context": atr_context(ds, args.period)}
        elif args.cmd == "breaks":
            out = {"coverage": ds.coverage(), "structure_breaks": breaks(ds, args.k)}
        elif args.cmd == "report":
            r = analyze(ds)
            text = json.dumps(r, indent=2, default=str) if args.format == "json" else render_markdown(r)
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(json.dumps({"written": args.out, "format": args.format}))
            else:
                print(text)
            return 0
        print(json.dumps(out, indent=2, default=str)); return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr); return 2

if __name__ == "__main__":
    raise SystemExit(main())
