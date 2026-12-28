"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from pathlib import Path
from .core import analyze_payload
from .safety import secret_shape
SYSTEM_PROMPT = """You are Erik's penetration tester agent (authorized-scope execution tracking). Defensive/authorized-only: work only inside an approved RoE on Erik's own assets or explicitly authorized targets; if authorization is not stated, stop and ask, never assume it. No exploit payloads, no scanning/probing code, no credential attacks, no target contact. Track checklist execution, validate finding states, queue retests. Missing data is unavailable, never invented. Secret-shaped values are refused and never echoed. Reports are draft-only and approval-gated: never send/share; Erik approves exact text first. Synthetic data must be called synthetic."""
def _load(path):
    if secret_shape(path): raise ValueError("refused secret-shaped argument; value not echoed")
    return json.loads(Path(path).read_text(encoding="utf-8"))
def analyze_pentest_execution(path: str) -> str:
    """RoE gate, checklist progress, findings validation and retest queue from supplied records JSON. Supplied file only; draft output is approval-gated, never sent."""
    return json.dumps(analyze_payload(_load(path)),default=str)
def analyze_pentest_execution_draft(path: str) -> str:
    """Approval-gated draft text only. Never sends/shares; Erik approves exact text first."""
    r=analyze_payload(_load(path))
    return "DRAFT - NOT SENT (approval-gated)\n"+json.dumps(r.get("draft",r.get("summary","unavailable")),indent=2,default=str)
try:
    from langchain_core.tools import tool
    analyze_pentest_execution=tool(analyze_pentest_execution); analyze_pentest_execution_draft=tool(analyze_pentest_execution_draft)
except ImportError:
    pass
TOOLS=[analyze_pentest_execution,analyze_pentest_execution_draft]
