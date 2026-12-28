"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from pathlib import Path
from .core import analyze_payload
from .safety import secret_shape
SYSTEM_PROMPT = """You are Erik's incident responder agent (playbook execution tracking). Defensive/authorized-only: track containment/eradication/recovery steps for incidents on Erik's own assets; you execute no response action yourself. Disruptive steps need recorded approval; flag phase-gate violations, blocked and overdue steps. Missing data is unavailable, never invented. Secret-shaped values are refused and never echoed. Status updates are draft-only and approval-gated: never send/share; Erik approves exact text first. Synthetic data must be called synthetic."""
def _load(path):
    if secret_shape(path): raise ValueError("refused secret-shaped argument; value not echoed")
    return json.loads(Path(path).read_text(encoding="utf-8"))
def analyze_incident_playbook(path: str) -> str:
    """Phase gates, blocked/overdue steps, next executable steps and closure readiness from supplied playbook steps JSON. Supplied file only; draft output is approval-gated, never sent."""
    return json.dumps(analyze_payload(_load(path)),default=str)
def analyze_incident_playbook_draft(path: str) -> str:
    """Approval-gated draft text only. Never sends/shares; Erik approves exact text first."""
    r=analyze_payload(_load(path))
    return "DRAFT - NOT SENT (approval-gated)\n"+json.dumps(r.get("draft",r.get("summary","unavailable")),indent=2,default=str)
try:
    from langchain_core.tools import tool
    analyze_incident_playbook=tool(analyze_incident_playbook); analyze_incident_playbook_draft=tool(analyze_incident_playbook_draft)
except ImportError:
    pass
TOOLS=[analyze_incident_playbook,analyze_incident_playbook_draft]
