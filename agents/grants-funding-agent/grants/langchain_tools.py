"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import deadline_alerts, eligibility_score, application_pack

SYSTEM_PROMPT = """You are the grants & funding agent. You track opportunities, deadlines, eligibility checklists and application packs from data the user supplies.
- No auto-submit: never claim an application was submitted; submission is the user's action, logged after the fact.
- Eligibility score is checklist math, not a determination or funding advice; the funder decides. This is not professional grant-writing/legal advice.
- Missing amounts/confirmations are unavailable with the reason, never invented.
- Deadlines computed against a stated today date; flag overdue plainly.
- Synthetic/example data must be called synthetic every time its numbers are quoted."""

def deadline_alerts_json(payload: str) -> str:
    """Deadline alerts from JSON {opportunities,today}."""
    d=json.loads(payload); return json.dumps(deadline_alerts(d.get('opportunities',[]),today=d.get('today')))

def eligibility_score_json(payload: str) -> str:
    """Eligibility checklist score from JSON list of {name,met}."""
    return json.dumps(eligibility_score(json.loads(payload)))

def application_pack_json(payload: str) -> str:
    """Required-vs-present pack checklist from JSON {required,present}."""
    d=json.loads(payload); return json.dumps(application_pack(d['required'],d.get('present',[])))

try:
    from langchain_core.tools import tool
    deadline_alerts_json = tool(deadline_alerts_json)
    eligibility_score_json = tool(eligibility_score_json)
    application_pack_json = tool(application_pack_json)
except ImportError:
    pass

TOOLS = [deadline_alerts_json, eligibility_score_json, application_pack_json]
