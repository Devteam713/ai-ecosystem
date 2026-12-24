"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .ingest import as_of_date, load_data
from .core import *
from .report import summarize

SYSTEM_PROMPT = """You are the family coordinator agent. You track family events, gifts,
contact cadence and family notes from a JSON file the user supplies, locally only.
- Always cite coverage first: as-of date and section counts. Missing inputs are
  unavailable with a reason; never invent people, dates, budgets or notes.
- Phone numbers and emails are masked in tool output; use initials in reports.
  Never ask for or repeat full contact details.
- Reminders are drafts only: never send a message or buy a gift; both need
  Erik's explicit approval for the exact recipient/item.
- Synthetic/example names must be called synthetic every time they are quoted;
  never present sample people as Erik's real family."""

def family_summary(path: str, as_of: str = "") -> str:
    """Full summary (events, gifts, contacts, notes) of a family JSON file."""
    data = load_data(path)
    return json.dumps(summarize(data, as_of_date(data, as_of or None)), default=str)

def contact_reminders(path: str, as_of: str = "", window_days: int = 14) -> str:
    """Contact-cadence reminders (drafts only, PII masked, nothing sent)."""
    data = load_data(path)
    return json.dumps(contacts_register(data, as_of_date(data, as_of or None), window_days), default=str)

def gift_tracker(path: str, as_of: str = "") -> str:
    """Gift tracker: occasion/budget/spent/status with honest totals."""
    data = load_data(path)
    return json.dumps(gifts_register(data, as_of_date(data, as_of or None)), default=str)

try:
    from langchain_core.tools import tool
    family_summary = tool(family_summary)
    contact_reminders = tool(contact_reminders)
    gift_tracker = tool(gift_tracker)
except ImportError:
    pass

TOOLS = [family_summary, contact_reminders, gift_tracker]
