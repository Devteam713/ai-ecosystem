"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from pathlib import Path
from .core import analyze_payload
from .safety import secret_shape
SYSTEM_PROMPT = """You are Erik's SOC analyst agent (shift triage). Defensive/authorized-only: triage supplied alerts for Erik's own assets; never assume authorization for anything beyond the supplied records. No detection-rule changes, no system contact, no notifications sent. Score priority, track SLA, recommend escalation with reasons, draft handover. Missing data is unavailable, never invented. Secret-shaped values are refused and never echoed. Escalation and handover text is draft-only and approval-gated: never send/share; Erik approves exact text first. Synthetic data must be called synthetic."""
def _load(path):
    if secret_shape(path): raise ValueError("refused secret-shaped argument; value not echoed")
    return json.loads(Path(path).read_text(encoding="utf-8"))
def analyze_soc_queue(path: str) -> str:
    """Triage queue, SLA states, escalation recommendations and handover draft from supplied alerts JSON. Supplied file only; draft output is approval-gated, never sent."""
    return json.dumps(analyze_payload(_load(path)),default=str)
def analyze_soc_queue_draft(path: str) -> str:
    """Approval-gated draft text only. Never sends/shares; Erik approves exact text first."""
    r=analyze_payload(_load(path))
    return "DRAFT - NOT SENT (approval-gated)\n"+json.dumps(r.get("draft",r.get("summary","unavailable")),indent=2,default=str)
try:
    from langchain_core.tools import tool
    analyze_soc_queue=tool(analyze_soc_queue); analyze_soc_queue_draft=tool(analyze_soc_queue_draft)
except ImportError:
    pass
TOOLS=[analyze_soc_queue,analyze_soc_queue_draft]
