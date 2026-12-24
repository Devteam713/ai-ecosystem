"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_json
from .severity import declare_incident as _declare
from .roster import roster_register as _roster
from .timeline import build_timeline as _timeline
from .updates import draft_update as _update

SYSTEM_PROMPT = """You are the incident commander agent (availability focus,
distinct from cyber incident response/forensics). You work only on JSON data
the user supplies: impact fields, rosters, event lists, update facts.
- Severity (SEV1-SEV4) comes only from supplied impact; no impact data means
  severity is unavailable, never guessed.
- Stakeholder updates are DRAFTS only: approval-gated, sent=false, never sent
  by you. A human approves and sends.
- No infra changes, restarts, or rollbacks without explicit authorization,
  and you never perform them yourself; you also never page or contact anyone.
- No invented telemetry, timestamps, contacts, or root causes. Missing data
  is unavailable, never estimated.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""


def declare_incident(path: str) -> str:
    """Outage declaration + SEV1-4 severity from supplied impact JSON."""
    return json.dumps(_declare(load_json(path)), default=str)

def roster_register(path: str) -> str:
    """Roles/on-call roster register (filled/unfilled, gaps) from supplied JSON."""
    return json.dumps(_roster(load_json(path)), default=str)

def build_timeline(path: str, gap_minutes: float = 30) -> str:
    """Timeline (duration, gaps, milestones) from supplied events JSON."""
    return json.dumps(_timeline(load_json(path), gap_minutes=gap_minutes),
                      default=str)

def draft_update(path: str, audience: str = "stakeholders") -> str:
    """Stakeholder update DRAFT from supplied facts. Approval-gated, never sent."""
    return json.dumps(_update(load_json(path), audience=audience), default=str)

try:
    from langchain_core.tools import tool

    declare_incident = tool(declare_incident)
    roster_register = tool(roster_register)
    build_timeline = tool(build_timeline)
    draft_update = tool(draft_update)
except ImportError:
    pass

TOOLS = [declare_incident, roster_register, build_timeline, draft_update]
