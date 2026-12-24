"""CLI: python3 -m riskmanager <command> [options]
JSON on stdout except report (Markdown default). Exit 0 ok, 2 input error.
Paper only: kill-switch flags/halts simulated entries, executes nothing."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .ingest import (IngestError, load_book, load_positions_csv,
                     load_returns_csv, load_series_csv)
from .report import render_markdown
from .risk import analyze, correlation, drawdown, loss_limits, portfolio_heat

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def main(argv=None):
    p = argparse.ArgumentParser(prog="riskmanager",
        description="Trading risk checks over supplied book data (paper only).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("analyze", help="full book JSON: heat+corr+DD+losses+kill-switch")
    sp.add_argument("file")
    sp = sub.add_parser("heat", help="portfolio heat from positions CSV")
    sp.add_argument("file"); sp.add_argument("--equity", type=float, required=True)
    sp = sub.add_parser("correlation", help="correlation from wide returns CSV")
    sp.add_argument("file")
    sp = sub.add_parser("drawdown", help="drawdown from date,equity CSV")
    sp.add_argument("file"); sp.add_argument("--limit-pct", type=float, default=None)
    sp = sub.add_parser("losses", help="daily/weekly loss limits from date,pnl CSV")
    sp.add_argument("file"); sp.add_argument("--equity", type=float, required=True)
    sp.add_argument("--daily-limit-pct", type=float, default=2.0)
    sp.add_argument("--weekly-limit-pct", type=float, default=5.0)
    sp = sub.add_parser("report", help="Markdown/JSON report from book JSON")
    sp.add_argument("file")
    sp.add_argument("--format", choices=["markdown", "json"], default="markdown")
    sp.add_argument("--out", default=None)
    sub.add_parser("demo", help="run on labeled synthetic example book")
    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            r = analyze(load_book(EXAMPLES / "synthetic_book.json"))
            out = {"demo": True, "data_label": r["coverage"]["data_label"],
                   "file": "examples/synthetic_book.json", **r}
        elif args.cmd == "analyze":
            out = analyze(load_book(args.file))
        elif args.cmd == "heat":
            positions, synthetic = load_positions_csv(args.file)
            out = {"synthetic_sample": synthetic,
                   "portfolio_heat": portfolio_heat(positions, args.equity)}
        elif args.cmd == "correlation":
            returns, synthetic = load_returns_csv(args.file)
            out = {"synthetic_sample": synthetic, "correlation": correlation(returns)}
        elif args.cmd == "drawdown":
            curve, synthetic = load_series_csv(args.file, ["equity", "balance", "value"])
            out = {"synthetic_sample": synthetic,
                   "drawdown": drawdown(curve, args.limit_pct)}
        elif args.cmd == "losses":
            pnl, synthetic = load_series_csv(args.file, ["pnl", "profit", "pl"])
            out = {"synthetic_sample": synthetic,
                   "loss_limits": loss_limits(pnl, args.equity,
                                              args.daily_limit_pct,
                                              args.weekly_limit_pct)}
        elif args.cmd == "report":
            r = analyze(load_book(args.file))
            text = (json.dumps(r, indent=2, default=str)
                    if args.format == "json" else render_markdown(r))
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
