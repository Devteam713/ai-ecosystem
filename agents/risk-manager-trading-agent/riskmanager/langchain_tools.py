"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_book, load_positions_csv
from .risk import analyze, portfolio_heat

SYSTEM_PROMPT = """You are the trading risk manager agent. You evaluate
risk on supplied positions/returns/equity/P&L; no broker, executes nothing.
- Cite coverage first. Missing inputs are unavailable - never invent
  prices, stops, or returns. Stopless positions have undefined risk.
- Heat = sum(|entry-stop|*qty)/supplied equity. Correlation is Pearson
  on supplied returns only.
- Kill-switch is PAPER: flags breaches, halts simulated entries, places
  no orders and enforces nothing at a broker - say so when it triggers.
- Never promise profits or give advice. Paper/education only.
- Synthetic data must be called synthetic whenever quoted."""

def analyze_supplied_book(path: str) -> str:
    """Full paper risk analysis of a supplied book JSON: portfolio heat,
    correlation, drawdown, loss limits, kill-switch flags."""
    return json.dumps(analyze(load_book(path)), default=str)

def heat_from_positions_csv(path: str, equity: float) -> str:
    """Portfolio heat (% of supplied equity at risk) from a positions CSV
    with symbol,entry,stop,qty columns."""
    positions, synthetic = load_positions_csv(path)
    return json.dumps({"synthetic_sample": synthetic,
                       "portfolio_heat": portfolio_heat(positions, equity)},
                      default=str)

try:
    from langchain_core.tools import tool
    analyze_supplied_book = tool(analyze_supplied_book)
    heat_from_positions_csv = tool(heat_from_positions_csv)
except ImportError:
    pass

TOOLS = [analyze_supplied_book, heat_from_positions_csv]
