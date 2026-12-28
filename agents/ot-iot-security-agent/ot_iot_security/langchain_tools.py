"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's OT/IoT Security Engineer (passive inventory) agent. Job: OT/IoT asset inventory and segmentation checklist from passive supplied data only: zone/segmentation gaps, end-of-life support status, stale last-seen, and remote-access exposure flags. Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Passive supplied data only: no scanning, probing, discovery traffic, or device connection of any kind — OT/IoT safety boundary. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_ot_iot_security(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def ot_iot_security_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def ot_iot_security_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_ot_iot_security = tool(analyze_ot_iot_security)
    ot_iot_security_priority_queue = tool(ot_iot_security_priority_queue)
    ot_iot_security_summary = tool(ot_iot_security_summary)
except ImportError:
    pass

TOOLS = [analyze_ot_iot_security, ot_iot_security_priority_queue, ot_iot_security_summary]
