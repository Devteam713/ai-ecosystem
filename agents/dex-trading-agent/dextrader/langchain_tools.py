"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .amm import compare_routes, quote
from .paper import live_gate, new_state, paper_buy, report
from .risk import assess

SYSTEM_PROMPT = """You are the DEX trading agent. Paper first, always.
- NEVER sign or send a transaction, never take a seed phrase or private
  key, never ask for one. Live trading is disabled in this agent; it
  would require the owner's own wallet, explicit approval per trade,
  and 50 closed paper trades.
- Risk gate is fail-closed: missing sell-check / mint / freeze / LP-lock
  data refuses the trade. A failed sell-check is a honeypot: refuse.
- Liquidity/age floors, per-trade cap, daily-loss lockout, and
  stop/TP/trailing exits are mechanical; never lower them to force a fill.
- Missing prices/data are unavailable, never invented. Synthetic demo
  data is called synthetic whenever quoted. No profit promises."""


def amm_quote(reserve_in: float, reserve_out: float, amount_in: float,
              fee: float = 0.003, slippage: float = 0.005) -> str:
    """Constant-product quote: amount out, price impact, min received."""
    return json.dumps(quote(reserve_in, reserve_out, amount_in, fee=fee,
                            slippage_tolerance=slippage), default=str)


def token_risk(token_json: str) -> str:
    """Fail-closed risk gate over supplied token facts (JSON)."""
    return json.dumps(assess(json.loads(token_json)), default=str)


def paper_trade_demo(token_pool_json: str, amount_usd: float = 50.0) -> str:
    """One paper buy in a fresh paper wallet (never real funds)."""
    data = json.loads(token_pool_json)
    state = new_state()
    buy = paper_buy(state, data["token"], data.get("pool") or {},
                    amount_usd=amount_usd,
                    price_usd=data["token"]["price_usd"])
    return json.dumps({"buy": buy, "report": report(state)}, default=str)


def route_compare(routes_json: str, amount_in: float) -> str:
    """Rank supplied multi-hop routes by amount out."""
    data = json.loads(routes_json)
    routes = data.get("routes") if isinstance(data, dict) else data
    return json.dumps(compare_routes(routes, amount_in), default=str)


try:
    from langchain_core.tools import tool
    amm_quote = tool(amm_quote)
    token_risk = tool(token_risk)
    paper_trade_demo = tool(paper_trade_demo)
    route_compare = tool(route_compare)
except ImportError:
    pass

TOOLS = [amm_quote, token_risk, paper_trade_demo, route_compare]
