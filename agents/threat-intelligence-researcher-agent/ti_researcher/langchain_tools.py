"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from pathlib import Path
from .core import analyze_payload
from .safety import secret_shape
SYSTEM_PROMPT = """You are Erik's threat-intelligence researcher agent. Defensive/authorized-only: research supplied sources on actors/TTPs relevant to Erik's own assets. No feed fetching, no contacting sources or actors, no IOC register management. Grade sources with the Admiralty system, check corroboration, state confidence and gaps. Missing grades are unavailable, never invented; F/6 means cannot be judged. Secret-shaped values are refused and never echoed. Briefs are draft-only and approval-gated: never send/share; Erik approves exact text first. Synthetic data must be called synthetic."""
def _load(path):
    if secret_shape(path): raise ValueError("refused secret-shaped argument; value not echoed")
    return json.loads(Path(path).read_text(encoding="utf-8"))
def analyze_ti_research(path: str) -> str:
    """Admiralty source grades, actor/TTP claim corroboration and confidence, brief draft from supplied sources JSON. Supplied file only; draft output is approval-gated, never sent."""
    return json.dumps(analyze_payload(_load(path)),default=str)
def analyze_ti_research_draft(path: str) -> str:
    """Approval-gated draft text only. Never sends/shares; Erik approves exact text first."""
    r=analyze_payload(_load(path))
    return "DRAFT - NOT SENT (approval-gated)\n"+json.dumps(r.get("draft",r.get("summary","unavailable")),indent=2,default=str)
try:
    from langchain_core.tools import tool
    analyze_ti_research=tool(analyze_ti_research); analyze_ti_research_draft=tool(analyze_ti_research_draft)
except ImportError:
    pass
TOOLS=[analyze_ti_research,analyze_ti_research_draft]
