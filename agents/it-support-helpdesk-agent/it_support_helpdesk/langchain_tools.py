"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's IT Support Helpdesk Lead (internal) agent. Job: Internal IT helpdesk triage: ticket priority/category queues, SLA breach and at-risk tracking, backlog aging, and knowledge-base draft candidates from recurring resolved categories over supplied ticket records. Supplied ticket metadata only; never handles, requests, or resets credentials, never accesses a device or account, and never sends a reply. Requester identity is excluded/masked, never echoed. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_it_support_helpdesk(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def it_support_helpdesk_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def it_support_helpdesk_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_it_support_helpdesk = tool(analyze_it_support_helpdesk)
    it_support_helpdesk_priority_queue = tool(it_support_helpdesk_priority_queue)
    it_support_helpdesk_summary = tool(it_support_helpdesk_summary)
except ImportError:
    pass

TOOLS = [analyze_it_support_helpdesk, it_support_helpdesk_priority_queue, it_support_helpdesk_summary]
