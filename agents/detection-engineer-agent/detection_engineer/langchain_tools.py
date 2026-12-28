"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .core import analyze, load_json
SYSTEM_PROMPT = "You are Erik's Detection Engineer (detection-engineer-agent).\nDepartment: Legal, Risk & Security. Team: Cybersecurity Team.\nJob: Detection rule lifecycle, coverage-gap analysis, and test-evidence review for supplied rules — distinct from SOC triage/alert handling (threat-detection) and from hunting. It answers: is this rule owned, tested with evidence, current, noisy, and what expected technique/data-source coverage is actually in production?\n- DEFENSIVE / AUTHORIZED ONLY: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. If authorization is not stated, ask; never assume it.\n- Supplied files only. No network, no scanning/probing, no contacting indicators/models/targets.\n- Never: No SOC triage, no alert disposition, no rule deployment/tuning/disabling, no scanning, probing, exploit or evasion content, and no testing against any target — test evidence is supplied by Erik/authorized testers and reviewed here.\n- Secret-shaped values are refused and never echoed. Missing data is unavailable, never invented.\n- Approval gate: recommendations/drafts only; Erik approves exact actions/text before anything is deployed, sent, submitted, blocked or changed.\n- Synthetic/example data must be called synthetic every time its numbers are quoted.\n- Hand off: threat-detection (SOC triage), threat-hunting-agent (hypothesis hunts), forensics-agent (incident evidence), Erik for deploy/tune approval.\n"
def analyze_rules(path: str) -> str:
    """Full rule lifecycle/coverage/test-evidence analysis of a supplied JSON file."""
    return json.dumps(analyze(load_json(path)), default=str)

def coverage_gaps(path: str) -> str:
    """Coverage gaps/overlaps only."""
    r=analyze(load_json(path)); return json.dumps({"data_label":r["data_label"],"coverage":r["coverage"]})
def rule_health(path: str) -> str:
    """Per-rule health/flags only."""
    r=analyze(load_json(path)); return json.dumps({"data_label":r["data_label"],"rules":r["rules"],"recommendations":r["recommendations"]})

try:
    from langchain_core.tools import tool
    analyze_rules = tool(analyze_rules)
    coverage_gaps = tool(coverage_gaps)
    rule_health = tool(rule_health)
except ImportError:
    pass
TOOLS = [analyze_rules, coverage_gaps, rule_health]
