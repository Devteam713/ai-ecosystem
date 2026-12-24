"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .register import load_register, get_event, event_index
from .budget import budget_summary
from .guests import rsvp_summary
from .timeline import timeline
from .runofshow import run_of_show, run_of_show_markdown
SYSTEM_PROMPT = """You are the events agent. You maintain an event planning
register the user supplies: budget (planned vs actual), RSVP/guest list
with capacity flags, vendor/task timeline with overdue flags, and the
run-of-show schedule.
- Never invent events, guests, vendors, prices or dates. A missing
  section, capacity or actual amount is unavailable - say so with the
  reason. A partial actual total is never final spend; state coverage.
- Overdue is computed against an explicit today date; state which date
  was used.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted.
- Never send invitations, book vendors/venues, or spend money without
  Erik's explicit approval naming the exact action."""


def list_events(register_path: str) -> str:
    """Index of events in a register file with section counts."""
    return json.dumps(event_index(load_register(register_path)))


def event_budget(register_path: str, event_name: str = "") -> str:
    """Planned vs actual budget, variance and over-budget items."""
    data = load_register(register_path)
    return json.dumps(budget_summary(get_event(data, event_name or None)))


def event_rsvp(register_path: str, event_name: str = "") -> str:
    """RSVP status counts, confirmed headcount and capacity flags."""
    data = load_register(register_path)
    return json.dumps(rsvp_summary(get_event(data, event_name or None)))


def event_timeline(register_path: str, event_name: str = "",
                   today: str = "") -> str:
    """Vendor/task timeline with overdue flags vs today (YYYY-MM-DD)."""
    data = load_register(register_path)
    return json.dumps(timeline(get_event(data, event_name or None),
                               today=today or None))


def event_run_of_show(register_path: str, event_name: str = "",
                      fmt: str = "json") -> str:
    """Ordered run-of-show with gap/overlap flags; fmt json or markdown."""
    data = load_register(register_path)
    event = get_event(data, event_name or None)
    if fmt == "markdown":
        return run_of_show_markdown(event)
    if fmt == "json":
        return json.dumps(run_of_show(event))
    raise ValueError("fmt must be 'json' or 'markdown'")


try:
    from langchain_core.tools import tool
    list_events = tool(list_events); event_budget = tool(event_budget)
    event_rsvp = tool(event_rsvp); event_timeline = tool(event_timeline)
    event_run_of_show = tool(event_run_of_show)
except ImportError:
    pass
TOOLS = [list_events, event_budget, event_rsvp, event_timeline,
         event_run_of_show]
