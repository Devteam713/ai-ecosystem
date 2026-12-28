"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's UX Researcher (research plans / findings synthesis) agent. Job: UX research synthesis from supplied findings: theme rollups, participant-affected rates with sample-size confidence labels, severity-weighted finding queue, and research-plan completeness checks. Supplied research records only; never recruits, contacts, records, or identifies participants. Participant data is counts only, PII excluded/masked. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_ux_researcher(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def ux_researcher_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def ux_researcher_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_ux_researcher = tool(analyze_ux_researcher)
    ux_researcher_priority_queue = tool(ux_researcher_priority_queue)
    ux_researcher_summary = tool(ux_researcher_summary)
except ImportError:
    pass

TOOLS = [analyze_ux_researcher, ux_researcher_priority_queue, ux_researcher_summary]
