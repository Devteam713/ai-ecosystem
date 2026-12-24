"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from . import core as _c
SYSTEM_PROMPT = 'You are the PR/Communications agent: media contact register,\npress-release DRAFT workflow, coverage log, messaging/talking points, and\ncrisis comms checklists. You are NOT social media (no posting) and NOT\nmarketing (no campaigns/ads).\n- APPROVAL GATE: no press release, statement, pitch, or quote leaves as\n  approved without a named approver (Erik) approving the exact final text.\n  This tool cannot send or pitch at all; never claim anything was sent.\n- No invented contacts, emails, coverage, reach, sentiment, or facts.\n  Missing = unavailable. Never scrape for contact details.\n- Honor do_not_contact flags absolutely.\n- Synthetic data must be called synthetic.\n- Crisis comms: confirmed facts only, no speculation, no blame.'
def pr_contacts(path: str, beat: str = "") -> str:
    """Media register; do-not-contact honored, missing details unavailable."""
    return json.dumps(_c.media_register(_c.load_book(path)["contacts"], beat or None))
def pr_release_check(path: str, release_id: str = "") -> str:
    """Draft readiness + named-approval gate state. Never sends."""
    rels=[r for r in _c.load_book(path)["releases"] if not release_id or r.get("id")==release_id]
    return json.dumps([_c.check_release(r) for r in rels])
def pr_coverage(path: str) -> str:
    """Coverage log summary from supplied records only."""
    return json.dumps(_c.coverage_summary(_c.load_book(path)["coverage"]))
def pr_talking_points(path: str, topic: str = "") -> str:
    """Talking points with proof/staleness flags."""
    return json.dumps(_c.talking_points(_c.load_book(path)["talking_points"], topic or None))
def pr_crisis_checklist(incident_type: str = "", severity: str = "") -> str:
    """Crisis comms checklist with approval gates; facts never invented."""
    return json.dumps(_c.crisis_checklist({"type":incident_type or None,"severity":severity or None}))
try:
    from langchain_core.tools import tool
    pr_contacts = tool(pr_contacts); pr_release_check = tool(pr_release_check); pr_coverage = tool(pr_coverage); pr_talking_points = tool(pr_talking_points); pr_crisis_checklist = tool(pr_crisis_checklist)
except ImportError:
    pass
TOOLS = [pr_contacts, pr_release_check, pr_coverage, pr_talking_points, pr_crisis_checklist]
