"""CLI: python3 -m tradejournal <command> [file] [options]
JSON on stdout except report (Markdown default). Exit 0 ok, 2 input error.
Analysis of supplied journal only; no trades placed. Paper/education."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .journal import IngestError, TAXONOMY, analyze, load_journal
from .report import render_markdown

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def main(argv=None):
    p = argparse.ArgumentParser(prog="tradejournal",
        description="Trade journal analytics over supplied CSV/JSON (paper/education).")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_text in [
            ("analyze", "full journal analysis"),
            ("by-setup", "performance by setup"),
            ("mistakes", "performance by mistake tag + taxonomy"),
            ("equity", "equity curve (cumulative P&L) + expectancy"),
            ("report", "Markdown or JSON report")]:
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file")
        if name == "report":
            sp.add_argument("--format", choices=["markdown", "json"],
                            default="markdown")
            sp.add_argument("--out", default=None)
    sub.add_parser("taxonomy", help="print the published mistake taxonomy")
    sub.add_parser("demo", help="run on labeled synthetic example journal")
    args = p.parse_args(argv)
    try:
        if args.cmd == "taxonomy":
            out = {"taxonomy": {k: sorted(v) for k, v in TAXONOMY.items()},
                   "note": "unknown tags are kept as-is and reported unmapped"}
        elif args.cmd == "demo":
            r = analyze(load_journal(EXAMPLES / "synthetic_journal.csv"))
            out = {"demo": True, "data_label": r["coverage"]["data_label"],
                   "file": "examples/synthetic_journal.csv", **r}
        else:
            r = analyze(load_journal(args.file))
            if args.cmd == "analyze":
                out = r
            elif args.cmd == "by-setup":
                out = {"coverage": r["coverage"],
                       "performance_by_setup": r["performance_by_setup"]}
            elif args.cmd == "mistakes":
                out = {"coverage": r["coverage"],
                       "performance_by_mistake_tag": r["performance_by_mistake_tag"],
                       "taxonomy": r["taxonomy"]}
            elif args.cmd == "equity":
                out = {"coverage": r["coverage"], "overall": r["overall"],
                       "equity_curve_cumulative_pnl": r["equity_curve_cumulative_pnl"],
                       "max_drawdown_usd_on_cumulative_pnl":
                           r["max_drawdown_usd_on_cumulative_pnl"]}
            elif args.cmd == "report":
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
