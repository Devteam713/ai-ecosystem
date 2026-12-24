"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents).
PAPER / EDUCATION ONLY: no tool here can place an order, connect to a
broker/exchange, or use a key - those capabilities do not exist here.
"""
from __future__ import annotations

import json

from .positions import evaluate_positions, load_positions
from .pricing import greeks as _greeks
from .pricing import implied_volatility as _iv
from .risk import risk_report
from .strategies import build_strategy, payoff_summary, payoff_table

SYSTEM_PROMPT = """You are the options trader agent: a PAPER-TRADING and
EDUCATION tool for options math. You price European options
(Black-Scholes), compute Greeks, solve implied volatility, build
strategy expiry payoffs, check structural risk, and track hypothetical
paper positions from a JSON file the user supplies.
- PAPER ONLY: you cannot place live orders, connect to a broker or
  exchange, or use API keys, and you must never claim otherwise or
  present a paper result as a real trade or real money.
- Never promise, predict or imply profit. Payoffs, max profit/loss and
  breakevens are arithmetic at expiry before fees/slippage/taxes;
  model prices are estimates under stated assumptions, not quotes.
- Always state model limits when quoting numbers: European exercise,
  constant volatility/rate; real US equity options are usually
  American-style with early-assignment risk this model omits.
- Missing inputs (spot, volatility, premium, time) are unavailable:
  say so with the reason, never invent a market value.
- Flag defined vs undefined risk every time: naked/unlimited-loss
  structures and short-leg assignment exposure get named explicitly,
  and a net credit is never called profit.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted."""


def _floats(csv: str) -> list[float]:
    return [float(x) for x in csv.split(",") if x.strip()]


def price_option(kind: str, spot: float, strike: float, years: float,
                 rate: float = 0.0, volatility: float = 0.20,
                 dividend_yield: float = 0.0) -> str:
    """Black-Scholes price + Greeks (delta/gamma/theta/vega/rho).
    kind: call|put. Paper/education only."""
    return json.dumps(_greeks(kind, spot, strike, years, rate, volatility,
                              dividend_yield))


def solve_implied_volatility(kind: str, market_price: float, spot: float,
                             strike: float, years: float,
                             rate: float = 0.0) -> str:
    """Implied volatility from a supplied option price; reports failure
    in-band when no volatility reproduces the price."""
    return json.dumps(_iv(kind, market_price, spot, strike, years, rate))


def strategy_payoff(strategy: str, strikes: str, premiums: str,
                    kind: str = "call", side: str = "long",
                    quantity: int = 1) -> str:
    """Expiry payoff summary + table + risk checks. strategy:
    single|vertical|straddle|strangle|iron_condor. strikes/premiums are
    comma-separated in the builder's leg order (see README)."""
    legs = build_strategy(strategy, _floats(strikes), _floats(premiums),
                          kind=kind, side=side, quantity=quantity)
    return json.dumps({"strategy": strategy,
                       "summary": payoff_summary(legs),
                       "payoff_table": payoff_table(legs),
                       "risk": risk_report(legs)})


def paper_positions(path: str, spot: float = None,
                    volatility: float = None, rate: float = 0.0) -> str:
    """Evaluate a paper-positions JSON file: P&L at expiry and
    mark-to-model where inputs exist, unavailable where they do not."""
    book = load_positions(path)
    return json.dumps(evaluate_positions(book, spot=spot,
                                         volatility=volatility, rate=rate))


try:
    from langchain_core.tools import tool

    price_option = tool(price_option)
    solve_implied_volatility = tool(solve_implied_volatility)
    strategy_payoff = tool(strategy_payoff)
    paper_positions = tool(paper_positions)
except ImportError:
    pass

TOOLS = [price_option, solve_implied_volatility, strategy_payoff,
         paper_positions]
