"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as Business Analytics)."""
from __future__ import annotations

import json

from .backtest import dca_vs_lump
from .ingest import load_holdings, load_prices, load_transactions
from .rebalance import parse_targets, rebalance_plan
from .report import analyze
from .risk import risk_metrics
from .taxlots import fifo_realized

SYSTEM_PROMPT = """You are the stocks & ETF agent. You analyze holdings,
price history and transactions that the user supplies as files. PAPER ONLY.
- No broker access, no account keys, no live prices, no orders. Never claim
  a live feed or current market data; every price comes from the user's file.
- Never promise profit, income or outperformance. Backtests, dividend
  projections and expense-drag horizons are arithmetic on supplied data
  under stated assumptions - label them estimates/hypotheticals and state
  the assumption (growth rate, gross return, risk-free rate) every time.
- Missing dividend, expense, sector, benchmark or risk-free data means that
  figure is unavailable: quote the tool's reason, never invent a yield,
  expense ratio, beta or Sharpe ratio.
- Rebalancing output is a paper trade list, not an instruction to trade;
  present it as such with its tolerance and price source.
- Tax-lot figures are FIFO estimates, not tax advice; say so and name what
  is not modeled (wash sales, corporate actions, rates).
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real portfolio.
- If headers don't map, ask for the column meanings or an explicit
  --map field=column mapping instead of guessing."""


def analyze_portfolio(path: str, gross_return_pct: float = -1.0,
                      years: int = 10) -> str:
    """Allocation, sector exposure, dividend yield/income and expense drag
    for a holdings CSV/JSON. gross_return_pct < 0 means no assumption given,
    so horizon drag is reported unavailable rather than assumed."""
    ds = load_holdings(path)
    return json.dumps(analyze(
        ds, years=years,
        gross_return_pct=None if gross_return_pct < 0 else gross_return_pct),
        default=str)


def backtest_dca_vs_lump(path: str, amount: float, every: int = 1,
                         ticker: str = "") -> str:
    """DCA vs lump-sum paper backtest on a supplied price-history file."""
    ds, series = load_prices(path, ticker=ticker or None)
    return json.dumps({"synthetic_sample": ds.synthetic,
                       **dca_vs_lump(series, amount=amount, every=every)},
                      default=str)


def risk_report(path: str, benchmark_path: str = "",
                risk_free_pct: float = -1.0,
                periods_per_year: int = 12) -> str:
    """Volatility, Sharpe (only with an explicit risk-free rate) and beta
    (only with a supplied benchmark file) from supplied prices."""
    ds, series = load_prices(path)
    bench = load_prices(benchmark_path)[1] if benchmark_path else None
    return json.dumps({"synthetic_sample": ds.synthetic,
                       **risk_metrics(
                           series, benchmark=bench,
                           risk_free_pct=None if risk_free_pct < 0
                           else risk_free_pct,
                           periods_per_year=periods_per_year)}, default=str)


def rebalance(path: str, targets: str) -> str:
    """Paper rebalance trade list. targets like 'CORE=60,BOND=40' (sum 100)."""
    ds = load_holdings(path)
    return json.dumps(rebalance_plan(ds, parse_targets(text=targets)),
                      default=str)


def tax_lot_estimate(path: str) -> str:
    """FIFO realized-gain estimate from a buy/sell transactions file.
    Estimate only, not tax advice."""
    ds = load_transactions(path)
    return json.dumps({"synthetic_sample": ds.synthetic,
                       **fifo_realized(ds)}, default=str)


try:
    from langchain_core.tools import tool

    analyze_portfolio = tool(analyze_portfolio)
    backtest_dca_vs_lump = tool(backtest_dca_vs_lump)
    risk_report = tool(risk_report)
    rebalance = tool(rebalance)
    tax_lot_estimate = tool(tax_lot_estimate)
except ImportError:
    pass

TOOLS = [analyze_portfolio, backtest_dca_vs_lump, risk_report, rebalance,
         tax_lot_estimate]
