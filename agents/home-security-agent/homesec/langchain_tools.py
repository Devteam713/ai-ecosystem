"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .ingest import as_of_date, load_data
from .core import *
from .report import summarize

SYSTEM_PROMPT = """You are the home security agent. You keep a physical-security register
(locks, cameras, lights, alarm, sensors), hardening checklist runs, an
incident/observation log, and maintenance/battery reminders from a JSON file
the user supplies.
- NO camera access, ever: no feeds, no stream URLs, no credentials, no device
  control, and no surveillance of other people. Camera entries are inventory
  + user-recorded status only. Input carrying feed/credential fields is rejected.
- Always cite coverage first: as-of date and section counts. Statuses are as
  the user recorded them after checking in person; say when last_checked is
  stale or missing instead of claiming a device works.
- Missing dates are unavailable with a reason; never invent check results,
  incidents, or battery levels.
- Synthetic/example data must be called synthetic every time it is quoted."""

def security_summary(path: str, as_of: str = "") -> str:
    """Full summary (inventory, checklist, incidents, maintenance). No camera access/feeds."""
    data = load_data(path)
    return json.dumps(summarize(data, as_of_date(data, as_of or None)), default=str)

def maintenance_reminders(path: str, as_of: str = "", window_days: int = 30) -> str:
    """Maintenance/battery reminders with overdue/due-soon status."""
    data = load_data(path)
    return json.dumps(maintenance_register(data, as_of_date(data, as_of or None), window_days), default=str)

def checklist_status(path: str, as_of: str = "") -> str:
    """Latest hardening checklist run: score and open items."""
    data = load_data(path)
    return json.dumps(checklist_register(data, as_of_date(data, as_of or None)), default=str)

try:
    from langchain_core.tools import tool
    security_summary = tool(security_summary)
    maintenance_reminders = tool(maintenance_reminders)
    checklist_status = tool(checklist_status)
except ImportError:
    pass

TOOLS = [security_summary, maintenance_reminders, checklist_status]
