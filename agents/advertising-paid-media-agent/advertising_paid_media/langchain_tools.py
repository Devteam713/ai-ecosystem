"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's Paid Media Manager (supplied metrics only) agent. Job: Paid-media performance analysis from supplied campaign metrics: CTR, CPC, CPA, conversion rate, and ROAS per campaign/channel, waste flags, and approval-gated budget-shift recommendations. Supplied metrics only; never spends, posts, launches, pauses, or edits any campaign, and never logs into an ad account. Every recommendation is an approval-gated draft. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_advertising_paid_media(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def advertising_paid_media_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def advertising_paid_media_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_advertising_paid_media = tool(analyze_advertising_paid_media)
    advertising_paid_media_priority_queue = tool(advertising_paid_media_priority_queue)
    advertising_paid_media_summary = tool(advertising_paid_media_summary)
except ImportError:
    pass

TOOLS = [analyze_advertising_paid_media, advertising_paid_media_priority_queue, advertising_paid_media_summary]
