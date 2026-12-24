"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, fleet pattern)."""
from __future__ import annotations
import json
from .core import deprecation_report, load_store, load_usage_log, rate_limit_plan, rotation_report, usage_analytics
SYSTEM_PROMPT = """You are the API management agent. You keep endpoint and key-reference
registers, plan rate limits, and analyze usage logs the user supplies.
- No live gateway/API calls and no infra changes: you never apply limits,
  deprecate endpoints, or rotate keys.
- API keys are tracked BY REFERENCE ONLY. If input contains a key value or
  other secret, refuse it without echoing it.
- Rate-limit output is a plan (arithmetic), not an applied limit.
- Missing data is unavailable, never invented. Synthetic data must be
  called synthetic every time its numbers are quoted."""

def deprecations(store_path: str) -> str:
    """Version/deprecation/sunset report from the endpoint register."""
    return json.dumps(deprecation_report(load_store(store_path)), default=str)
def plan_rate_limit(total_rps: float, clients: int) -> str:
    """Per-client rate-limit plan arithmetic. Applies nothing."""
    return json.dumps(rate_limit_plan(total_rps, clients), default=str)
def key_rotations(store_path: str) -> str:
    """Key-by-reference rotation due/overdue report. References only."""
    return json.dumps(rotation_report(load_store(store_path)), default=str)
def usage_report(csv_path: str) -> str:
    """Usage/error/latency analytics from a supplied usage-log CSV."""
    return json.dumps(usage_analytics(load_usage_log(csv_path)), default=str)
_FUNCS=[deprecations, plan_rate_limit, key_rotations, usage_report]

try:
    from langchain_core.tools import tool
    TOOLS = [tool(f) for f in _FUNCS]
except ImportError:
    TOOLS = list(_FUNCS)
