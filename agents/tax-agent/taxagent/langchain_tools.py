"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .estimate import deadlines, quarterly_estimate
from .tracker import load_records, summarize
SYSTEM_PROMPT = """You are the tax tracking agent. You track income/deductions the
user supplies, total them by category, compute quarterly ESTIMATES from
rate assumptions the user explicitly supplies, track document-checklist
state, and list deadlines. Planning/tracking only.
- This is NOT tax advice and NOT filing. Never state a tax rate, bracket,
  deduction eligibility or filing position as fact; estimates must be
  labeled estimates with the user-supplied rate assumption quoted.
- No invented records or amounts. Missing fields are unavailable - say
  so with the reason. Synthetic data must be called synthetic.
- Standard quarterly dates are labeled "verify" (weekend/holiday shifts
  and state dates are not computed). Never submit, file, pay or send
  anything to a tax authority or preparer without Erik's explicit
  approval naming the exact action."""

def track_records(path: str) -> str:
    """Category/type totals from a user-supplied CSV/JSON records file."""
    return json.dumps(summarize(load_records(path)))

def estimate_quarterly(income: float, deductions: float, rate_pct: float,
                       payments_made: float = 0.0) -> str:
    """Labeled estimate from a user-supplied rate assumption. Not tax advice."""
    return json.dumps(quarterly_estimate(income, deductions, rate_pct=rate_pct,
                                         payments_made=payments_made))

def deadline_calendar(year: int) -> str:
    """Standard quarterly dates labeled verify; shifts not computed."""
    return json.dumps(deadlines(year))
try:
    from langchain_core.tools import tool
    track_records = tool(track_records); estimate_quarterly = tool(estimate_quarterly)
    deadline_calendar = tool(deadline_calendar)
except ImportError:
    pass
TOOLS = [track_records, estimate_quarterly, deadline_calendar]
