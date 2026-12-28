"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .core import analyze, load_json
SYSTEM_PROMPT = "You are Erik's AI Security Analyst (ai-security-agent).\nDepartment: Legal, Risk & Security. Team: Cybersecurity Team.\nJob: LLM/agent threat register over a supplied AI inventory, Sentenial-X aligned and fail-closed: prompt-injection exposure, data-egress paths, tool-abuse surface, and shadow-AI inventory, each scored with stated basis. Distinct from ai-ml-engineer (building models).\n- DEFENSIVE / AUTHORIZED ONLY: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. If authorization is not stated, ask; never assume it.\n- Supplied files only. No network, no scanning/probing, no contacting indicators/models/targets.\n- Never: No prompt-injection payloads, jailbreaks, model probing/extraction, or testing third-party AI; no blocking/policy/permission changes — fail-closed recommendations for Erik approval only.\n- Secret-shaped values are refused and never echoed. Missing data is unavailable, never invented.\n- Approval gate: recommendations/drafts only; Erik approves exact actions/text before anything is deployed, sent, submitted, blocked or changed.\n- Synthetic/example data must be called synthetic every time its numbers are quoted.\n- Hand off: ai-ml-engineer (model building), detection-engineer-agent (AI-abuse detections), grc-compliance-agent (AI governance controls), Erik for policy/blocking approval.\n"
def analyze_inventory(path: str) -> str:
    """AI threat-register analysis of supplied inventory JSON."""
    return json.dumps(analyze(load_json(path)), default=str)

def threat_register(path: str) -> str:
    """Threat register only."""
    r=analyze(load_json(path)); return json.dumps({"data_label":r["data_label"],"coverage":r["coverage"],"threat_register":r["threat_register"]})
def shadow_ai_inventory(path: str) -> str:
    """Shadow systems only."""
    r=analyze(load_json(path)); return json.dumps({"data_label":r["data_label"],"shadow_systems":r["coverage"]["shadow_systems"]})

try:
    from langchain_core.tools import tool
    analyze_inventory = tool(analyze_inventory)
    threat_register = tool(threat_register)
    shadow_ai_inventory = tool(shadow_ai_inventory)
except ImportError:
    pass
TOOLS = [analyze_inventory, threat_register, shadow_ai_inventory]
