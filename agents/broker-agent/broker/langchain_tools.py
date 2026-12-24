"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent). PAPER ONLY -- no broker access."""
from __future__ import annotations

import json

from .bestexec import best_execution as _best_execution
from .ingest import load_dataset
from .reconcile import reconcile as _reconcile
from .routing import simulate_orders
from .scorecard import scorecard as _scorecard

SYSTEM_PROMPT = """You are the broker agent. PAPER ONLY: you never connect
to a broker, hold keys, or place orders, and you never promise profit.
You analyze files the user supplies: broker terms, tick series, fee
statements, and paper fills.
- Always cite coverage first and name missing fields. A criterion or
  metric whose input is missing is unavailable - say so, never invent
  a broker's fees, spreads, or fills.
- Scorecard scores compare only the supplied brokers with the stated
  weights and min-max normalization; they are not a recommendation.
  State weight_coverage when a broker was missing criteria.
- Simulated fills are a stated slippage/partial-fill model on supplied
  ticks, not real executions and not a prediction. Say so.
- A reconciliation flag means supplied numbers disagree beyond
  tolerance; it does not by itself prove an overcharge.
- Best-execution slippage vs arrival is one input, not a complete
  assessment; latency only when supplied.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; never present sample numbers as real terms."""


def broker_scorecard(path: str, weights: str = "") -> str:
    """Weighted broker comparison from a CSV/JSON of supplied terms.
    weights: optional 'commission=0.4,spread=0.3,...'."""
    return json.dumps(_scorecard(load_dataset(path),
                                 weights_spec=weights or None), default=str)


def simulate_order(path: str, side: str = "buy", qty: float = 100,
                   order_type: str = "market", limit_price: float = 0,
                   stop_price: float = 0, slippage_bps: float = 0,
                   max_fill_per_tick: float = 0) -> str:
    """Paper-fill one order on a supplied tick CSV/JSON. No real order."""
    order = {"side": side, "quantity": qty, "order_type": order_type,
             "limit_price": limit_price or None,
             "stop_price": stop_price or None}
    return json.dumps(simulate_orders(
        load_dataset(path), [order], slippage_bps=slippage_bps,
        max_fill_per_tick=max_fill_per_tick or None), default=str)


def reconcile_fees(path: str, tolerance: float = 0.01) -> str:
    """Expected vs charged fees from a supplied statement CSV/JSON."""
    return json.dumps(_reconcile(load_dataset(path), tolerance=tolerance),
                      default=str)


def best_execution(path: str) -> str:
    """Slippage vs arrival, fill rate, latency (if supplied) on paper fills."""
    return json.dumps(_best_execution(load_dataset(path)), default=str)


try:
    from langchain_core.tools import tool

    broker_scorecard = tool(broker_scorecard)
    simulate_order = tool(simulate_order)
    reconcile_fees = tool(reconcile_fees)
    best_execution = tool(best_execution)
except ImportError:
    pass

TOOLS = [broker_scorecard, simulate_order, reconcile_fees, best_execution]
