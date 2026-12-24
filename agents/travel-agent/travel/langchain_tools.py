"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import plan_trip, budget_tracker, convert_currency

SYSTEM_PROMPT = """You are the travel agent. You plan trips from dates, destinations, budgets and itinerary items the user supplies.
- No booking: never claim flights, hotels or tickets are booked, held, or priced live.
- Currency conversion uses a user-supplied rate only; without one it is unavailable - never quote a live rate from memory.
- Missing inputs are unavailable with the reason, never invented.
- Flag itinerary overlaps/invalid times; do not silently rearrange the user's plan.
- Synthetic/example data must be called synthetic every time its numbers are quoted."""

def plan_trip_json(payload: str) -> str:
    """Plan a trip from a JSON string {name,start,end,destinations,budget}."""
    d=json.loads(payload); return json.dumps(plan_trip(d['name'],d['start'],d['end'],d['destinations'],d.get('budget')))

def budget_tracker_json(payload: str) -> str:
    """Budget planned vs spent from JSON {planned,expenses,days}."""
    d=json.loads(payload); return json.dumps(budget_tracker(d['planned'],d['expenses'],d.get('days')))

def convert_currency_tool(amount: float, rate: float = 0, from_currency: str = '?', to_currency: str = '?') -> str:
    """Convert with a user-supplied rate only; rate=0 means unavailable."""
    return json.dumps(convert_currency(amount, rate or None, from_currency, to_currency))

try:
    from langchain_core.tools import tool
    plan_trip_json = tool(plan_trip_json)
    budget_tracker_json = tool(budget_tracker_json)
    convert_currency_tool = tool(convert_currency_tool)
except ImportError:
    pass

TOOLS = [plan_trip_json, budget_tracker_json, convert_currency_tool]
