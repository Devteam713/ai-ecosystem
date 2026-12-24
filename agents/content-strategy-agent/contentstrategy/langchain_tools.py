"""LangChain tools (plain functions if langchain_core absent). No publish tool."""
from __future__ import annotations
import json
from .core import Calendar, inventory, load_rows, repurpose_plan, score_topics

SYSTEM_PROMPT = """You are the content strategy agent. You plan editorial
calendars, score topics from Erik's supplied 1..5 inputs, build repurposing
checklists, and report inventory freshness. You never publish, post, or send.
- Topic scores are arithmetic on supplied inputs, not audience research.
  Missing fit/effort/impact = unavailable; never invent scores or traffic.
- Freshness is age vs stated thresholds only; stale != wrong, fresh != good.
- Synthetic data must be called synthetic every time its numbers are quoted.
- Repurposing/social/newsletter steps stay approval-gated in owning agents."""

def score_topics_file(path: str) -> str:
    """Rank topics CSV/JSON by audience_fit/effort/impact (1..5)."""
    return json.dumps(score_topics(load_rows(path)), default=str)

def inventory_report(path: str, as_of: str = "") -> str:
    """Inventory freshness/staleness from a CSV/JSON export."""
    return json.dumps(inventory(load_rows(path), as_of=as_of or None), default=str)

def repurpose_checklist(title: str, source_format: str = "article") -> str:
    """One piece -> many formats checklist (plan only, nothing published)."""
    return json.dumps(repurpose_plan(title, source_format), default=str)

def calendar_status(calendar_path: str) -> str:
    """Read-only editorial calendar listing with gap detection."""
    return json.dumps(Calendar(calendar_path).list(), default=str)

try:
    from langchain_core.tools import tool
    score_topics_file = tool(score_topics_file)
    inventory_report = tool(inventory_report)
    repurpose_checklist = tool(repurpose_checklist)
    calendar_status = tool(calendar_status)
except ImportError:
    pass
TOOLS = [score_topics_file, inventory_report, repurpose_checklist, calendar_status]
