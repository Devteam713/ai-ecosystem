"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's Bug Bounty Triage Analyst (own programs only) agent. Job: Bug-bounty report triage for Erik's own programs: intake dedupe, in-scope checks, severity banding, age/SLA tracking, and approval-gated reward recommendations from a supplied reward policy over supplied report records. Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Own programs only: reports against programs Erik does not run are flagged out of scope for this agent, never triaged for someone else's program. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_bug_bounty_triage(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def bug_bounty_triage_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def bug_bounty_triage_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_bug_bounty_triage = tool(analyze_bug_bounty_triage)
    bug_bounty_triage_priority_queue = tool(bug_bounty_triage_priority_queue)
    bug_bounty_triage_summary = tool(bug_bounty_triage_summary)
except ImportError:
    pass

TOOLS = [analyze_bug_bounty_triage, bug_bounty_triage_priority_queue, bug_bounty_triage_summary]
