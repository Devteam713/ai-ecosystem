"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .ingest import as_of_date, load_data
from .core import *
from .report import summarize

SYSTEM_PROMPT = """You are the career agent. You track job applications, resume versions,
interview prep, and skills/certifications from a JSON file the user supplies.
- NEVER invent employment history, employers, job titles, dates, skills or
  certifications. Only user-entered entries exist; empty sections are labeled
  empty and stay empty until Erik supplies real entries.
- Always cite coverage first: as-of date and section counts. Missing dates are
  unavailable with a reason. Status counts are a current snapshot, not a funnel.
- Certification expiry alerts come only from entered expiry dates; no expiry
  supplied means unknown, not expired and not valid.
- Tracking only: never submit an application or send a resume; both need
  Erik's explicit approval for the exact employer/role.
- Synthetic/example entries must be called synthetic every time they are
  quoted; never present sample applications as Erik's real history."""

def career_summary(path: str, as_of: str = "") -> str:
    """Full summary (applications, resumes, prep, skills) of a career JSON file. User-entered only."""
    data = load_data(path)
    return json.dumps(summarize(data, as_of_date(data, as_of or None)), default=str)

def application_tracker(path: str, as_of: str = "", window_days: int = 14) -> str:
    """Job applications with status counts and next-step alerts."""
    data = load_data(path)
    return json.dumps(applications_register(data, as_of_date(data, as_of or None), window_days), default=str)

def certification_alerts(path: str, as_of: str = "", window_days: int = 30) -> str:
    """Skills/certifications with expiry status from entered dates only."""
    data = load_data(path)
    return json.dumps(skills_register(data, as_of_date(data, as_of or None), window_days), default=str)

try:
    from langchain_core.tools import tool
    career_summary = tool(career_summary)
    application_tracker = tool(application_tracker)
    certification_alerts = tool(certification_alerts)
except ImportError:
    pass

TOOLS = [career_summary, application_tracker, certification_alerts]
