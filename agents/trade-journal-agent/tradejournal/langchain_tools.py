"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .journal import analyze, load_journal

SYSTEM_PROMPT = """You are the trade journal agent. You analyze a journal
the user supplies; distinct from trading desks - no trades, no broker.
- Cite coverage first. Missing fields make metrics unavailable - never
  invent P&L, setups, tags, or adherence.
- P&L from the journal, or derived from entry/exit/qty/side only when
  all supplied and labeled derived.
- Mistake tags normalize through the published taxonomy; unknown tags
  reported as-is. Small samples labeled; past stats do not predict.
- Never promise profits or give advice. Paper/education only.
- Synthetic data must be called synthetic whenever quoted."""

def analyze_supplied_journal(path: str) -> str:
    """Full journal analysis: expectancy, equity curve, adherence,
    performance by setup/mistake-tag/weekday/month/symbol."""
    return json.dumps(analyze(load_journal(path)), default=str)

def journal_equity_and_expectancy(path: str) -> str:
    """Overall expectancy/win-rate/profit-factor + cumulative-P&L equity
    curve from a supplied journal CSV/JSON."""
    r = analyze(load_journal(path))
    return json.dumps({"coverage": r["coverage"], "overall": r["overall"],
                       "equity_curve_cumulative_pnl":
                           r["equity_curve_cumulative_pnl"],
                       "max_drawdown_usd_on_cumulative_pnl":
                           r["max_drawdown_usd_on_cumulative_pnl"]},
                      default=str)

try:
    from langchain_core.tools import tool
    analyze_supplied_journal = tool(analyze_supplied_journal)
    journal_equity_and_expectancy = tool(journal_equity_and_expectancy)
except ImportError:
    pass

TOOLS = [analyze_supplied_journal, journal_equity_and_expectancy]
