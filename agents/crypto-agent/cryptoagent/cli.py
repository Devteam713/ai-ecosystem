"""CLI: python3 -m cryptoagent <command> ...

JSON on stdout, except `report` (Markdown by default). Exit codes:
0 ok (unavailable values are reported in-band), 2 usage/input error -
including refused secret-shaped input. PAPER ONLY throughout.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .dca import backtest_dca, plan_dca
from .ingest import (IngestError, load_dataset, load_prices,
                     parse_assignments, price_series)
from .portfolio import portfolio
from .rebalance import rebalance
from .report import render_markdown
from .safety import SecretRefused, scan_text
from .stats import price_stats

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _demo() -> dict:
    tx = load_dataset(EXAMPLES / "synthetic_transactions.csv")
    prices = load_prices(EXAMPLES / "synthetic_prices.csv")
    hist = load_dataset(EXAMPLES / "synthetic_price_history.csv")
    series = price_series(hist, "BTC")
    pf = portfolio(tx, prices)
    values = {a: e["market_value"] for a, e in pf["assets"].items()
              if isinstance(e["market_value"], (int, float))}
    return {
        "demo": True,
        "data_label": "SYNTHETIC SAMPLE DATA - generated example with "
                      "invented prices, not Erik's holdings and not "
                      "market quotes",
        "mode": "PAPER ONLY - no wallet/exchange access, nothing executed",
        "portfolio": pf,
        "dca_plan_example": plan_dca(100, 12, fee_pct=0.5,
                                     slippage_pct=0.1,
                                     assumed_price=prices["BTC"]),
        "dca_backtest_example": backtest_dca(series, 100, fee_pct=0.5,
                                             slippage_pct=0.1),
        "price_stats_example": price_stats(series, periods_per_year=52),
        "rebalance_example": rebalance(
            values, {"BTC": 60, "ETH": 30, "SOL": 10},
            prices=prices, fee_pct=0.5),
    }


def _values_from(args) -> tuple[dict, dict]:
    """Current values + prices for rebalance, from --values or a file."""
    prices = load_prices(args.prices, args.price or "")
    if args.values:
        return parse_assignments(args.values, "values"), prices
    if not args.file:
        raise IngestError("rebalance needs a transactions/holdings file "
                          "or --values BTC=6000,ETH=4000")
    pf = portfolio(load_dataset(args.file), prices)
    missing = pf["totals"]["missing_prices"]
    if missing:
        raise IngestError(f"missing user-supplied prices for {missing}; "
                          "supply --prices FILE or --price ASSET=...")
    values = {a: e["market_value"] for a, e in pf["assets"].items()
              if isinstance(e["market_value"], (int, float))
              and e["quantity"] > 0}
    return values, prices


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="cryptoagent",
        description="Paper-only crypto portfolio/DCA/rebalance math "
                    "over user-supplied files. No wallet/exchange "
                    "access, no keys, no live prices.")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_prices(sp):
        sp.add_argument("--prices", default=None,
                        help="CSV/JSON file of asset,price (user-supplied)")
        sp.add_argument("--price", default=None,
                        help="ASSET=price,... assignments (user-supplied)")
        return sp

    sp = add_prices(sub.add_parser(
        "portfolio", help="holdings, allocation, FIFO/average cost basis, "
                          "realized/unrealized P&L"))
    sp.add_argument("file", help="transactions or holdings CSV/JSON")
    sp = add_prices(sub.add_parser("report", help="portfolio report"))
    sp.add_argument("file")
    sp.add_argument("--format", choices=["markdown", "json"],
                    default="markdown")
    sp.add_argument("--out", default=None)

    sp = sub.add_parser("dca-plan", help="DCA contribution/fee plan")
    sp.add_argument("--amount", type=float, required=True)
    sp.add_argument("--periods", type=int, required=True)
    sp.add_argument("--interval", default="monthly")
    sp.add_argument("--fee-pct", type=float, default=0.0)
    sp.add_argument("--slippage-pct", type=float, default=0.0)
    sp.add_argument("--assumed-price", type=float, default=None,
                    help="user-supplied price for unit estimate")

    sp = sub.add_parser("dca-backtest",
                        help="backtest DCA on supplied price history")
    sp.add_argument("file", help="price history CSV/JSON (date,price)")
    sp.add_argument("--amount", type=float, required=True)
    sp.add_argument("--asset", default=None)
    sp.add_argument("--every", type=int, default=1,
                    help="buy every N rows of the history")
    sp.add_argument("--fee-pct", type=float, default=0.0)
    sp.add_argument("--slippage-pct", type=float, default=0.0)

    sp = sub.add_parser("stats", help="volatility/drawdown of a series")
    sp.add_argument("file")
    sp.add_argument("--asset", default=None)
    sp.add_argument("--periods-per-year", type=float, default=None)
    sp.add_argument("--risk-free-pct", type=float, default=None)

    sp = add_prices(sub.add_parser(
        "rebalance", help="paper trade list to target weights"))
    sp.add_argument("file", nargs="?", default=None,
                    help="transactions/holdings file (or use --values)")
    sp.add_argument("--values", default=None,
                    help="current values ASSET=usd,... instead of a file")
    sp.add_argument("--targets", required=True,
                    help="ASSET=pct,... summing to 100 (or fractions "
                         "summing to 1)")
    sp.add_argument("--fee-pct", type=float, default=0.0)
    sp.add_argument("--min-trade-usd", type=float, default=0.0)

    sub.add_parser("demo", help="run on the labeled synthetic examples")

    args = p.parse_args(argv)
    try:
        for value in vars(args).values():  # refuse secrets in any arg
            if isinstance(value, str):
                scan_text(value, mnemonic=True)
        if args.cmd == "demo":
            out = _demo()
        elif args.cmd in ("portfolio", "report"):
            result = portfolio(
                load_dataset(args.file),
                load_prices(args.prices, args.price or ""))
            if args.cmd == "portfolio":
                out = result
            else:
                text = (json.dumps(result, indent=2, default=str)
                        if args.format == "json"
                        else render_markdown(result))
                if args.out:
                    Path(args.out).write_text(text, encoding="utf-8")
                    print(json.dumps({"written": args.out,
                                      "format": args.format}))
                else:
                    print(text)
                return 0
        elif args.cmd == "dca-plan":
            out = plan_dca(args.amount, args.periods,
                           interval=args.interval, fee_pct=args.fee_pct,
                           slippage_pct=args.slippage_pct,
                           assumed_price=args.assumed_price)
        elif args.cmd == "dca-backtest":
            ds = load_dataset(args.file)
            out = {"coverage": ds.coverage(),
                   **backtest_dca(price_series(ds, args.asset),
                                  args.amount, every=args.every,
                                  fee_pct=args.fee_pct,
                                  slippage_pct=args.slippage_pct)}
        elif args.cmd == "stats":
            ds = load_dataset(args.file)
            out = {"coverage": ds.coverage(),
                   **price_stats(price_series(ds, args.asset),
                                 periods_per_year=args.periods_per_year,
                                 risk_free_annual_pct=args.risk_free_pct)}
        elif args.cmd == "rebalance":
            values, prices = _values_from(args)
            out = rebalance(values,
                            parse_assignments(args.targets, "targets"),
                            prices=prices, fee_pct=args.fee_pct,
                            min_trade_usd=args.min_trade_usd)
        else:  # pragma: no cover - argparse restricts choices
            p.error(f"unknown command {args.cmd}")
        print(json.dumps(out, indent=2, default=str))
        return 0
    except (IngestError, SecretRefused, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
