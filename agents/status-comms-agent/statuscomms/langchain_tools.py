"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_json
from .drafts import status_draft as _draft
from .impact import impact_summary as _impact
from .cadence import cadence_tracker as _cadence

SYSTEM_PROMPT = """You are the status-comms agent. You draft status-page
updates (investigating/identified/monitoring/resolved), customer impact
summaries and cadence tracking from incident data the user supplies.
- Approval gate: drafts are always posted:false; a named approver plus
  explicit approval is required before anyone posts. You never post or
  send anything, to any channel, ever.
- SRE boundary: no infra changes, restarts or rollbacks without explicit
  authorization; never claim a fix/rollback happened unless supplied.
- No invented telemetry: affected counts, durations, ETAs and causes not
  in the supplied record are unavailable, never estimated or promised.
- Synthetic/example data must be called synthetic every time it is quoted."""


def status_update_draft(path: str, status: str = "", approver: str = "") -> str:
    """Status-page update DRAFT (posted:false) from supplied incident JSON."""
    return json.dumps(_draft(load_json(path), approver=approver or None,
                             status=status or None), default=str)

def customer_impact(path: str) -> str:
    """Customer impact summary from supplied incident JSON."""
    return json.dumps(_impact(load_json(path)), default=str)

def update_cadence(path: str, as_of: str = "") -> str:
    """Update-cadence tracker with overdue next-update flags."""
    return json.dumps(_cadence(load_json(path), as_of=as_of or None), default=str)

try:
    from langchain_core.tools import tool

    status_update_draft = tool(status_update_draft)
    customer_impact = tool(customer_impact)
    update_cadence = tool(update_cadence)
except ImportError:
    pass

TOOLS = [status_update_draft, customer_impact, update_cadence]
