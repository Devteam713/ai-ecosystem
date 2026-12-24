"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json

from .chores import chore_schedule
from .ingest import as_of_date, load_home
from .report import summarize
from .schedule import bills_summary

SYSTEM_PROMPT = """You are the home agent. You track household inventory,
maintenance, bills/subscriptions, warranties and chore rotation from a
JSON file the user supplies.
- Always cite coverage first: as-of date and section counts. A value
  whose inputs are missing is unavailable - say so with the reason,
  never estimate or invent it. A known subtotal is not the total.
- Bill due dates from due_day assume prior occurrences were paid; say so
  when quoting them. Monthly totals are monthly equivalents by frequency.
- Serial and account numbers are masked in tool output; never ask for or
  repeat the full numbers.
- Chore assignments follow the stated rotation; completion rates cover
  logged entries only.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real home.
- Tracking only: no bill payment, no shopping, no smart-home control,
  no insurance valuation advice."""


def home_summary(path: str, as_of: str = "") -> str:
    """Full summary (inventory, maintenance, bills, warranties, chores)
    of a home JSON file. as_of: optional YYYY-MM-DD."""
    data = load_home(path)
    return json.dumps(summarize(data, as_of_date(data, as_of or None)),
                      default=str)


def bill_alerts(path: str, as_of: str = "", window_days: int = 14) -> str:
    """Bills/subscriptions with due alerts and the monthly total."""
    data = load_home(path)
    return json.dumps(bills_summary(
        data, as_of_date(data, as_of or None), window_days), default=str)


def chore_rotation(path: str, start: str = "", days: int = 14) -> str:
    """Chore rotation assignments from start (default the file's as_of)
    for the given number of days."""
    from .ingest import parse_date
    data = load_home(path)
    return json.dumps(chore_schedule(
        data, parse_date(start, "start") or as_of_date(data), days),
        default=str)


try:
    from langchain_core.tools import tool

    home_summary = tool(home_summary)
    bill_alerts = tool(bill_alerts)
    chore_rotation = tool(chore_rotation)
except ImportError:
    pass

TOOLS = [home_summary, bill_alerts, chore_rotation]
