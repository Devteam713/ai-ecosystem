"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as Business Analytics).
PAPER ONLY: supplied prices/rates only, no feeds, orders or keys."""
from __future__ import annotations

import json

from . import journal as _journal
from .correlation import correlation_matrix
from .pairs import margin as _margin
from .pairs import pip_value as _pip_value
from .pairs import position_size as _position_size
from .pairs import swap_cost as _swap_cost
from .sessions import sessions_at

SYSTEM_PROMPT = """You are the forex agent. PAPER ONLY: you do forex math
(pip value, position sizing, margin, spread/swap cost, sessions,
correlation, paper journal) on prices and rates the user supplies.
- There is no live feed, no broker connection, no order placement and
  no API key. Never claim a current price; ask the user for the price,
  conversion rate and broker swap figures you need.
- Never promise or imply profit. Sizing math states the loss IF the
  stop fills at the stated pips; real stops can slip or gap.
- State conventions when they matter: JPY pip 0.01 vs 0.0001, standard
  lot 100,000 units, conversion rate account-per-quote, swap signed
  pips/night with triple-Wednesday modeling, fixed UTC session windows
  (DST/holidays shift real edges).
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; paper journal results are hypothetical.
- Correlation describes supplied history only and changes over time."""


def calculate_pip_value(pair: str, lots: float = 1.0,
                        account_currency: str = "USD",
                        price: float = 0.0, conversion_rate: float = 0.0) -> str:
    """Pip value in account currency. price/conversion_rate 0 = omit
    (conversion derived exactly only if account is base or quote)."""
    return json.dumps(_pip_value(pair, lots, account_currency,
                                 price or None, conversion_rate or None))


def position_size(pair: str, balance: float, risk_pct: float,
                  stop_pips: float, account_currency: str = "USD",
                  price: float = 0.0, conversion_rate: float = 0.0) -> str:
    """Lots so a stop_pips loss equals risk_pct of balance (paper math)."""
    return json.dumps(_position_size(pair, balance, risk_pct, stop_pips,
                                     account_currency, price or None,
                                     conversion_rate or None))


def margin_requirements(pair: str, lots: float, price: float,
                        leverage: float, account_currency: str = "USD",
                        equity: float = 0.0,
                        conversion_rate: float = 0.0) -> str:
    """Required margin, plus free margin/margin level if equity given."""
    return json.dumps(_margin(pair, lots, price, leverage, account_currency,
                              conversion_rate or None,
                              equity=equity or None))


def swap_cost(pair: str, lots: float, side: str, swap_pips_per_night: float,
              nights: int = 1, wednesday_rollovers: int = 0,
              account_currency: str = "USD", price: float = 0.0,
              conversion_rate: float = 0.0) -> str:
    """Signed rollover total; swap pips/night supplied from broker table."""
    kw = {"swap_long_pips": swap_pips_per_night} if side == "long" \
        else {"swap_short_pips": swap_pips_per_night}
    return json.dumps(_swap_cost(pair, lots, side, nights=nights,
                                 wednesday_rollovers=wednesday_rollovers,
                                 account_currency=account_currency,
                                 price=price or None,
                                 conversion_rate=conversion_rate or None, **kw))


def session_status(utc_time: str = "") -> str:
    """Session windows/overlaps in UTC; utc_time 'HH:MM' checks openness."""
    return json.dumps(sessions_at(utc_time or None))


def pair_correlation(path: str, basis: str = "returns") -> str:
    """Pearson correlation matrix from a supplied CSV/JSON price file."""
    return json.dumps(correlation_matrix(path, basis=basis))


def journal_summary(path: str = "forex_journal.json") -> str:
    """Paper journal summary: open/closed counts, net P&L by currency."""
    return json.dumps(_journal.summary(path))


try:
    from langchain_core.tools import tool

    calculate_pip_value = tool(calculate_pip_value)
    position_size = tool(position_size)
    margin_requirements = tool(margin_requirements)
    swap_cost = tool(swap_cost)
    session_status = tool(session_status)
    pair_correlation = tool(pair_correlation)
    journal_summary = tool(journal_summary)
except ImportError:
    pass

TOOLS = [calculate_pip_value, position_size, margin_requirements, swap_cost,
         session_status, pair_correlation, journal_summary]
