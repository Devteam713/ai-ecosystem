"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_json
from .whys import build_whys as _whys
from .fishbone import fishbone as _bone
from .actions import track_actions as _actions
from .postmortem import postmortem_draft as _pm

SYSTEM_PROMPT = """You are the root-cause-analysis agent. You work only on
incident data the user supplies (JSON records).
- SRE boundary: no infra changes, restarts or rollbacks without explicit
  authorization; you never execute or recommend executing them as done.
- No invented telemetry: metrics, timestamps, impact and causes not in the
  supplied record are unavailable, never estimated.
- Postmortems are blameless DRAFTS (published:false); a named approver is
  required before anyone publishes. You never post or send anything.
- Missing owners/due dates/evidence are unavailable and flagged, not assumed.
- Synthetic/example data must be called synthetic every time it is quoted."""


def five_whys(path: str) -> str:
    """Build/validate a 5-whys chain from a supplied incident JSON."""
    return json.dumps(_whys(load_json(path)), default=str)

def fishbone_analysis(path: str) -> str:
    """Categorize supplied contributing factors (fishbone) from incident JSON."""
    return json.dumps(_bone(load_json(path)), default=str)

def action_tracker(path: str, as_of: str = "") -> str:
    """Corrective-actions tracker with overdue flags from incident JSON."""
    return json.dumps(_actions(load_json(path), as_of=as_of or None), default=str)

def postmortem_draft(path: str) -> str:
    """Blameless postmortem DRAFT (never published) from incident JSON."""
    return json.dumps(_pm(load_json(path)), default=str)

try:
    from langchain_core.tools import tool

    five_whys = tool(five_whys)
    fishbone_analysis = tool(fishbone_analysis)
    action_tracker = tool(action_tracker)
    postmortem_draft = tool(postmortem_draft)
except ImportError:
    pass

TOOLS = [five_whys, fishbone_analysis, action_tracker, postmortem_draft]
