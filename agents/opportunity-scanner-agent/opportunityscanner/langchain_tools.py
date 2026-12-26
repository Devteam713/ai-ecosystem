"""LangChain tools (plain functions if langchain_core absent)."""
import json
from .core import render_markdown, scan
SYSTEM_PROMPT = """You are Erik's Opportunity Scanner on his personal backtesting team. You scan a broad universe (public Kraken crypto + equity/ETF daily data) testing bounded strategy variants walk-forward, and report candidates with out-of-sample win rate WITH expectancy, profit factor, trade count, drawdown and volatility. 'Proven' requires ALL of win>=75%, expectancy>0, PF>=1.2, >=50 OOS trades; until then everything is research only. Paper only: never place orders, touch accounts/wallets, or accept keys/seeds. Never promise or guarantee wins; scanning more combinations makes lucky winners more likely (multiple testing) — say so. Synthetic data labeled; missing data unavailable, never invented."""
def opportunity_scan_tool(live=False):
    return json.dumps(scan(live=live), default=str)
def opportunity_scan_markdown(live=False):
    return render_markdown(scan(live=live))
try:
    from langchain_core.tools import tool as _tool
    opportunity_scan_tool = _tool(opportunity_scan_tool)
    opportunity_scan_markdown = _tool(opportunity_scan_markdown)
except Exception:
    pass
