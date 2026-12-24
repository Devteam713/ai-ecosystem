"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .ingest import as_of_date, load_data
from .core import *
from .report import summarize

SYSTEM_PROMPT = """You are the errands/concierge agent. You manage an errand/task queue,
a shopping list with a budget estimate, appointment booking drafts, and
recurring errands from a JSON file the user supplies.
- Appointment drafts are approval-gated and booked is ALWAYS false: never
  book, reschedule, or claim anything is booked. Erik books/confirms himself.
- Shopping estimates use only user-supplied prices; missing price means the
  total is unavailable with a labeled known subtotal. Never fetch or invent
  live prices, and never place an order.
- Always cite coverage first: as-of date and section counts. Queue order is
  priority, then due date; missing due dates are unavailable, not assumed.
- Synthetic/example data must be called synthetic every time it is quoted."""

def errands_summary(path: str, as_of: str = "") -> str:
    """Full summary (queue, shopping, appointment drafts, recurring). Never books/orders."""
    data = load_data(path)
    return json.dumps(summarize(data, as_of_date(data, as_of or None)), default=str)

def errand_queue(path: str, as_of: str = "", window_days: int = 7) -> str:
    """Open errands sorted by priority then due date, with overdue flags."""
    data = load_data(path)
    return json.dumps(queue_register(data, as_of_date(data, as_of or None), window_days), default=str)

def shopping_estimate(path: str, as_of: str = "") -> str:
    """Shopping budget estimate from supplied prices only."""
    data = load_data(path)
    return json.dumps(shopping_register(data, as_of_date(data, as_of or None)), default=str)

try:
    from langchain_core.tools import tool
    errands_summary = tool(errands_summary)
    errand_queue = tool(errand_queue)
    shopping_estimate = tool(shopping_estimate)
except ImportError:
    pass

TOOLS = [errands_summary, errand_queue, shopping_estimate]
