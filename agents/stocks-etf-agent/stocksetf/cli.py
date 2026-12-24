"""CLI: python3 -m stocksetf <command> [file] [options]

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable figures are reported in-band, not errors),
2 usage/input error with a clean `error: ...` on stderr.
Paper only: no broker, no keys, no live feed, no orders."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .backtest import dca_vs_lump
from .ingest import (IngestError, load_holdings, load_prices,
                     load_transactions)
from .portfolio import allocation, dividends, expense_drag
from .rebalance import parse_targets, rebalance_plan
from .report import analyze, render_markdown
from .risk import risk_metrics
from .taxlots import fifo_realized

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
SYNTHETIC_LABEL = ("SYNTHETIC SAMPLE DATA - generated example tickers/"
                   "prices, not Erik's holdings and not real securities")


def _demo() -> dict:
    holdings = load_holdings(EXAMPLES / "synthetic_holdings.csv")
    _, prices = load_prices(EXAMPLES / "synthetic_prices.csv")
    _, bench = load_prices(EXAMPLES / "synthetic_benchmark.csv")
    txns = load_transactions(EXAMPLES / "synthetic_transactions.csv")
    targets = parse_targets(path=str(EXAMPLES / "synthetic_targets.csv"))
    return {
        "demo": True, "data_label": SYNTHETIC_LABEL, "paper_only": True,
        "holdings_file": "examples/synthetic_holdings.csv",
        "analysis": analyze(holdings, years=20, gross_return_pct=6.0,
                            dividend_years=5, dividend_growth_pct=2.0),
        "demo_assumptions": {
            "expense_horizon": "20 years at hypothetical 6%/yr gross "
                               "(assumption for fee-drag comparison only, "
                               "not a forecast)",
            "dividend_projection": "5 years at assumed 2%/yr dividend "
                                   "growth (not promised)",
            "risk_free_pct_annual": 4.0, "periods_per_year": 12},
        "backtest_dca_vs_lump": {
            "file": "examples/synthetic_prices.csv",
            **dca_vs_lump(prices, amount=12000)},
        "risk_vs_benchmark": {
            "files": ["examples/synthetic_prices.csv",
                      "examples/synthetic_benchmark.csv"],
            **risk_metrics(prices, benchmark=bench, risk_free_pct=4.0,
                           periods_per_year=12)},
        "rebalance_paper_plan": rebalance_plan(holdings, targets),
        "tax_lots_fifo_estimate": fifo_realized(txns),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="stocksetf",
        description="Paper-only stocks & ETF analytics over files you "
                    "supply (no broker, no live feed).")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("file", help="CSV or JSON data file")
        sp.add_argument("--map", default=None,
                        help="explicit mapping, e.g. price=last,ticker=sym")
        return sp

    sp = add("analyze", "allocation + dividends + expenses")
    sp.add_argument("--years", type=int, default=10,
                    help="expense-drag horizon years")
    sp.add_argument("--gross-return-pct", type=float, default=None,
                    help="hypothetical gross return %%/yr assumption "
                         "(required for horizon drag; never assumed)")
    sp.add_argument("--dividend-years", type=int, default=5)
    sp.add_argument("--dividend-growth-pct", type=float, default=0.0)
    add("allocation", "weights + sector exposure")
    sp = add("dividends", "yield + income projection (supplied dividends)")
    sp.add_argument("--years", type=int, default=5)
    sp.add_argument("--growth-pct", type=float, default=0.0,
                    help="assumed dividend growth %%/yr (default 0=flat)")
    sp = add("expenses", "expense-ratio drag")
    sp.add_argument("--years", type=int, default=None)
    sp.add_argument("--gross-return-pct", type=float, default=None)
    sp = add("backtest", "DCA vs lump-sum on supplied price history")
    sp.add_argument("--amount", type=float, required=True)
    sp.add_argument("--ticker", default=None,
                    help="filter a multi-ticker price file")
    sp.add_argument("--every", type=int, default=1,
                    help="DCA buy every N price points")
    sp.add_argument("--fee-per-trade", type=float, default=0.0)
    sp = add("risk", "volatility / Sharpe / beta from supplied prices")
    sp.add_argument("--ticker", default=None)
    sp.add_argument("--benchmark", default=None,
                    help="benchmark price-history file (for beta)")
    sp.add_argument("--risk-free-pct", type=float, default=None,
                    help="annual risk-free rate %% (required for Sharpe)")
    sp.add_argument("--periods-per-year", type=int, default=12,
                    help="data spacing: 12 monthly, 252 daily")
    sp = add("rebalance", "paper trade list to target weights")
    sp.add_argument("--targets", default=None, help="e.g. CORE=60,BOND=40")
    sp.add_argument("--targets-file", default=None)
    sp.add_argument("--tolerance-pct", type=float, default=0.5)
    add("taxlots", "FIFO realized-gain estimate (not tax advice)")
    sp = add("report", "Markdown/JSON portfolio report")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)
    sp.add_argument("--years", type=int, default=10)
    sp.add_argument("--gross-return-pct", type=float, default=None)
    sub.add_parser("demo", help="run on the labeled synthetic example data")

    args = p.parse_args(argv)
    try:
        if args.cmd == "demo":
            print(json.dumps(_demo(), indent=2, default=str))
            return 0
        if args.cmd in ("analyze", "allocation", "dividends", "expenses",
                        "rebalance", "report"):
            ds = load_holdings(args.file, map_override=args.map)
            if args.cmd == "analyze":
                out = analyze(ds, years=args.years,
                              gross_return_pct=args.gross_return_pct,
                              dividend_years=args.dividend_years,
                              dividend_growth_pct=args.dividend_growth_pct)
            elif args.cmd == "allocation":
                out = allocation(ds)
            elif args.cmd == "dividends":
                out = dividends(ds, years=args.years,
                                growth_pct=args.growth_pct)
            elif args.cmd == "expenses":
                out = expense_drag(ds, years=args.years,
                                   gross_return_pct=args.gross_return_pct)
            elif args.cmd == "rebalance":
                targets = parse_targets(text=args.targets,
                                        path=args.targets_file)
                out = rebalance_plan(ds, targets,
                                     tolerance_pct=args.tolerance_pct)
            else:  # report
                rep = analyze(ds, years=args.years,
                              gross_return_pct=args.gross_return_pct)
                text = (json.dumps(rep, indent=2, default=str)
                        if args.format == "json" else render_markdown(rep))
                if args.out:
                    Path(args.out).write_text(text, encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format}))
                else:
                    print(text)
                return 0
        elif args.cmd == "backtest":
            ds, series = load_prices(args.file, ticker=args.ticker,
                                     map_override=args.map)
            out = {"synthetic_sample": ds.synthetic,
                   **dca_vs_lump(series, amount=args.amount,
                                 every=args.every,
                                 fee_per_trade=args.fee_per_trade)}
        elif args.cmd == "risk":
            ds, series = load_prices(args.file, ticker=args.ticker,
                                     map_override=args.map)
            bench = None
            if args.benchmark:
                _, bench = load_prices(args.benchmark)
            out = {"synthetic_sample": ds.synthetic,
                   **risk_metrics(series, benchmark=bench,
                                  risk_free_pct=args.risk_free_pct,
                                  periods_per_year=args.periods_per_year)}
        elif args.cmd == "taxlots":
            ds = load_transactions(args.file, map_override=args.map)
            out = {"synthetic_sample": ds.synthetic, **fifo_realized(ds)}
        else:  # pragma: no cover
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
