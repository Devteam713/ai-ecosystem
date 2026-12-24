"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .indicators import vol_regime as _regime
from .ingest import load_dataset
from .realized import realized_volatility as _realized
from .report import analyze
from .sizing import vol_target_size as _size

SYSTEM_PROMPT = """You are the volatility agent. You analyze OHLCV bars the
user supplies as CSV; you have no market-data or options feed.
- Always cite coverage first: bars, date range, mapped/missing fields,
  invalid bars. A metric whose inputs are missing is unavailable - quote
  the reason, never estimate or invent it (especially implied vol: only
  report IV the user supplied or that is in their file).
- Name the estimator and window behind every vol number (close-to-close /
  Parkinson / Garman-Klass, full sample vs rolling window, annualization).
- Regime is relative to the dataset's own history, not an absolute or a
  trading signal. IV-vs-realized spread is descriptive, not evidence
  options are cheap/expensive and not a recommendation.
- EWMA/GARCH-lite output is a model estimate with an unfitted lambda;
  label it as such. Vol-target sizing is paper/education math only.
- Never promise profits or present any of this as investment advice or a
  trade instruction. No orders are placed.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as a real instrument's."""


def analyze_dataset(path: str, mapping: str = "") -> str:
    """Full volatility analysis of an OHLCV CSV: coverage, realized vol
    (3 estimators), rolling vol + percentile, regime, ATR, IV-vs-realized
    (only if IV is in the file), EWMA forecast estimate."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(analyze(ds), default=str)


def realized_volatility(path: str, window: int = 0) -> str:
    """Close-to-close, Parkinson and Garman-Klass realized vol.
    window=0 means full sample; otherwise last N returns/bars."""
    ds = load_dataset(path)
    return json.dumps(_realized(ds, window=window or None), default=str)


def vol_regime(path: str, window: int = 20) -> str:
    """Vol regime (low/normal/elevated/high/extreme) from the percentile
    rank of the latest rolling vol within its own history."""
    ds = load_dataset(path)
    return json.dumps(_regime(ds, window=window), default=str)


def paper_position_size(path: str, target_vol: float,
                        portfolio_value: float) -> str:
    """Paper vol-target sizing: weight = target_vol / estimated vol,
    capped at 1.0. Education only; no order, no return promise."""
    ds = load_dataset(path)
    return json.dumps(_size(ds, target_vol, portfolio_value), default=str)


try:
    from langchain_core.tools import tool

    analyze_dataset = tool(analyze_dataset)
    realized_volatility = tool(realized_volatility)
    vol_regime = tool(vol_regime)
    paper_position_size = tool(paper_position_size)
except ImportError:
    pass

TOOLS = [analyze_dataset, realized_volatility, vol_regime,
         paper_position_size]
