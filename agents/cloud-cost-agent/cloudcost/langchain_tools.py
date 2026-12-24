"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, fleet pattern)."""
from __future__ import annotations
import json
from .core import analyze, load_billing_csv, month_over_month, waste_flags
SYSTEM_PROMPT = """You are the cloud cost agent. You analyze billing CSVs the user supplies.
- No cloud/billing API calls, no credentials, no infra changes: you never
  resize, delete, or purchase anything.
- Waste flags (idle/oversized/untagged) are labeled heuristics over supplied
  utilization figures, not provider findings. Say so every time.
- Missing budgets, units, utilization, or months are unavailable - never
  invent a number to fill the gap.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""

def analyze_billing(csv_path: str, units: float = 0) -> str:
    """Full supplied-CSV analysis: by service/account/tag, waste, variance."""
    return json.dumps(analyze(load_billing_csv(csv_path), units=units or None), default=str)
def waste_report(csv_path: str) -> str:
    """Heuristic idle/oversized/untagged flags from a supplied billing CSV."""
    return json.dumps(waste_flags(load_billing_csv(csv_path)), default=str)
def variance_report(csv_path: str) -> str:
    """Month-over-month variance from a supplied billing CSV."""
    return json.dumps(month_over_month(load_billing_csv(csv_path)), default=str)
_FUNCS=[analyze_billing, waste_report, variance_report]

try:
    from langchain_core.tools import tool
    TOOLS = [tool(f) for f in _FUNCS]
except ImportError:
    TOOLS = list(_FUNCS)
