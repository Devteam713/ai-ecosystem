"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations
import json
from .ingest import load_dataset
from .structure import analyze, levels as _levels, regime as _regime

SYSTEM_PROMPT = """You are the market structure agent. You analyze OHLCV
bars the user supplies as CSV; you have no live market-data feed.
- Always cite coverage first. Missing inputs are unavailable - quote the
  reason, never invent values.
- Support/resistance and swing levels are DERIVED from supplied bars by
  the stated fractal/clustering method; descriptive geometry, not
  predictions or signals. Regime is a heuristic classification of the
  supplied window. Break flags describe closes beyond prior swings.
- Never promise profits or present this as advice or a trade instruction.
  No orders are placed; paper/education only.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""

def analyze_structure(path: str, mapping: str = "") -> str:
    """Full structure analysis of an OHLCV CSV: coverage, regime, ATR vol
    context, swings, derived S/R levels, structure-break flags."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(analyze(ds), default=str)

def derived_levels(path: str, k: int = 2, tolerance_pct: float = 0.5) -> str:
    """Derived support/resistance zones from clustered swing prices.
    Descriptive only; method and touch counts included."""
    ds = load_dataset(path)
    return json.dumps(_levels(ds, k, tolerance_pct), default=str)

def market_regime(path: str, fast: int = 20, slow: int = 50) -> str:
    """Trend/range/transition heuristic classification of supplied bars."""
    ds = load_dataset(path)
    return json.dumps(_regime(ds, fast, slow), default=str)

try:
    from langchain_core.tools import tool
    analyze_structure = tool(analyze_structure)
    derived_levels = tool(derived_levels)
    market_regime = tool(market_regime)
except ImportError:
    pass

TOOLS = [analyze_structure, derived_levels, market_regime]
