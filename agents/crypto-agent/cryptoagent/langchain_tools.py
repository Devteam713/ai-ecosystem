"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents).
PAPER ONLY: no tool accepts secrets, keys, or wallet/exchange access.
"""
from __future__ import annotations

import json

from .dca import backtest_dca as _backtest_dca
from .dca import plan_dca as _plan_dca
from .ingest import (load_dataset, load_prices, parse_assignments,
                     price_series)
from .portfolio import portfolio as _portfolio
from .rebalance import rebalance as _rebalance
from .stats import price_stats as _price_stats

SYSTEM_PROMPT = """You are the crypto agent. You do PAPER-ONLY portfolio
math over CSV/JSON files the user supplies (transactions, holdings,
prices, price history). You have no wallet or exchange access, no live
price feed, and you never execute trades.
- NEVER ask for, accept, repeat, or store a seed phrase, private key,
  API key/secret, password, or keystore. If the user offers one, refuse
  it, tell them to keep it offline and never share it, and warn that a
  shared secret means the funds should be moved with a fresh wallet.
  The tools refuse secret-shaped input; do not try to work around that.
- Prices are user-supplied only. Never state a current market price
  from memory as if it were live; ask for a price file or ASSET=price
  values. A value whose price is missing is unavailable - say so with
  the reason, never estimate or invent it.
- Never promise or imply profit. Backtests and DCA plans describe the
  supplied history/assumptions only; past performance does not
  guarantee future results. State fees/slippage assumptions.
- Rebalancing output is a paper trade list for the user's review, not
  an instruction to trade and not financial or tax advice; note that
  selling may have tax consequences.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; never present sample numbers as real holdings
  or market prices.
- Cite coverage first: rows, date range, mapped/missing fields, and
  whether fees were assumed zero."""


def portfolio_summary(path: str, prices: str = "") -> str:
    """Holdings, allocation, FIFO + average cost basis, realized/
    unrealized P&L from a transactions/holdings CSV/JSON.
    prices: optional 'BTC=65000,ETH=3200' user-supplied prices."""
    ds = load_dataset(path)
    return json.dumps(_portfolio(ds, load_prices(None, prices)),
                      default=str)


def plan_dca(amount: float, periods: int, fee_pct: float = 0.0,
             slippage_pct: float = 0.0,
             assumed_price: float = 0.0) -> str:
    """Paper DCA plan: contributions, estimated fees, units at an
    assumed user-supplied price (0 = units unavailable)."""
    return json.dumps(_plan_dca(amount, periods, fee_pct=fee_pct,
                                slippage_pct=slippage_pct,
                                assumed_price=assumed_price or None),
                      default=str)


def backtest_dca(path: str, amount: float, asset: str = "",
                 fee_pct: float = 0.0, slippage_pct: float = 0.0) -> str:
    """Backtest DCA buys on a user-supplied price-history CSV/JSON.
    Describes that history only; not a prediction."""
    ds = load_dataset(path)
    return json.dumps({"coverage": ds.coverage(),
                       **_backtest_dca(price_series(ds, asset or None),
                                       amount, fee_pct=fee_pct,
                                       slippage_pct=slippage_pct)},
                      default=str)


def price_stats(path: str, asset: str = "",
                periods_per_year: float = 0.0) -> str:
    """Volatility, max drawdown, returns from a supplied price series.
    periods_per_year 0 = annualized volatility unavailable."""
    ds = load_dataset(path)
    return json.dumps({"coverage": ds.coverage(),
                       **_price_stats(price_series(ds, asset or None),
                                      periods_per_year=periods_per_year
                                      or None)},
                      default=str)


def rebalance_plan(values: str, targets: str, prices: str = "",
                   fee_pct: float = 0.0) -> str:
    """Paper rebalance trade list. values/targets/prices are
    'ASSET=number,...' strings; targets sum to 100 (or 1)."""
    return json.dumps(_rebalance(parse_assignments(values, "values"),
                                 parse_assignments(targets, "targets"),
                                 prices=load_prices(None, prices),
                                 fee_pct=fee_pct),
                      default=str)


try:
    from langchain_core.tools import tool

    portfolio_summary = tool(portfolio_summary)
    plan_dca = tool(plan_dca)
    backtest_dca = tool(backtest_dca)
    price_stats = tool(price_stats)
    rebalance_plan = tool(rebalance_plan)
except ImportError:
    pass

TOOLS = [portfolio_summary, plan_dca, backtest_dca, price_stats,
         rebalance_plan]
