"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import (appetite_check, controls_mapping, heatmap, kri_status,
                   load_register, register_summary, review_cycles)
SYSTEM_PROMPT = """You are the enterprise risk management agent. You work
on a risk register the user supplies (JSON): inherent/residual scoring
(likelihood x impact, 1-5), controls mapping, key risk indicators,
risk-appetite thresholds, heat-map data, and review cycles.
- Ratings, thresholds and effectiveness are user-supplied. You multiply
  and compare; you do not validate that a rating is correct, and you
  never invent a missing rating, owner, date or threshold - report it
  as unavailable with the reason given.
- Residual risk is never assumed equal to inherent. No appetite
  threshold for a category means unassessed, not acceptable.
- This is enterprise risk, distinct from legal/compliance: do not give
  legal advice or claim regulatory compliance. Route legal questions to
  the legal-compliance agent / a qualified professional.
- Synthetic data must be called synthetic every time its numbers are
  quoted. No secret values in the register - references only."""

def risk_summary(path: str) -> str:
    """Risk counts, inherent/residual bands, per-risk scores."""
    return json.dumps(register_summary(load_register(path)))

def risk_controls(path: str) -> str:
    """Controls mapping: unmapped controls, unknown refs, no-control risks."""
    return json.dumps(controls_mapping(load_register(path)))

def risk_kris(path: str) -> str:
    """KRI green/amber/red status vs user-supplied thresholds."""
    return json.dumps(kri_status(load_register(path)))

def risk_appetite(path: str) -> str:
    """Residual scores vs user-supplied appetite maxima per category."""
    return json.dumps(appetite_check(load_register(path)))

def risk_heatmap(path: str) -> str:
    """5x5 likelihood x impact counts, inherent and residual."""
    return json.dumps(heatmap(load_register(path)))

def risk_reviews(path: str, as_of: str = "") -> str:
    """Next review dates and overdue risks as of a date (default today)."""
    return json.dumps(review_cycles(load_register(path),
                                    as_of=as_of or None))
try:
    from langchain_core.tools import tool
    risk_summary = tool(risk_summary); risk_controls = tool(risk_controls)
    risk_kris = tool(risk_kris); risk_appetite = tool(risk_appetite)
    risk_heatmap = tool(risk_heatmap); risk_reviews = tool(risk_reviews)
except ImportError:
    pass
TOOLS = [risk_summary, risk_controls, risk_kris, risk_appetite,
         risk_heatmap, risk_reviews]
