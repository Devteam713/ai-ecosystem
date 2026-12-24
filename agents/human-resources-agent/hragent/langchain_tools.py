"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json
from datetime import date

from .analytics import analytics as _analytics
from .directory import directory as _directory
from .ingest import load_hr, parse_date
from .pto import pto as _pto
from .report import analyze
from .training import training as _training

SYSTEM_PROMPT = """You are the human resources agent. You do planning/admin
math over HR records the user supplies as a JSON/CSV export (directory,
onboarding, PTO, reviews, training expiry, turnover/headcount, policy
acknowledgments).
- Always cite coverage first: sections present/missing and the as-of date.
  A section or field that is missing is unavailable - say so with the
  reason, never estimate or invent it (no assumed accrual rules, validity
  periods, or compliance deadlines).
- This is not legal, HR-policy, payroll, or benefits advice, and it makes
  no compliance determination. For those questions, tell the user to
  consult qualified HR/legal counsel; you only report what the supplied
  records show.
- Emails and phones are masked in tool output; never ask for or repeat
  raw personal contact details, SSNs, or other sensitive identifiers -
  they are not needed for this math.
- State methods when quoting numbers (e.g. turnover = terminations in
  trailing 365 days / average headcount; PTO days computed Mon-Fri when
  no explicit days field, holidays not subtracted).
- Overlap/expiry/overdue flags are prompts to check coverage and records,
  not findings of wrongdoing.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real workforce."""


def _as_of(text):
    parsed = parse_date(text) if text else None
    if text and parsed is None:
        raise ValueError(f"invalid as_of date: {text!r} (use YYYY-MM-DD)")
    return parsed or date.today()


def analyze_hr(path: str, as_of: str = "") -> str:
    """Full HR analysis (coverage, directory summary, onboarding, PTO,
    reviews, training, analytics, policies) of a JSON/CSV file."""
    return json.dumps(analyze(load_hr(path), _as_of(as_of)), default=str)


def employee_directory(path: str, search: str = "",
                       department: str = "") -> str:
    """Employee directory with masked emails/phones; optional search
    text and department filter."""
    return json.dumps(_directory(load_hr(path), search=search or None,
                                 department=department or None),
                      default=str)


def pto_status(path: str, as_of: str = "") -> str:
    """PTO balances, pending/upcoming requests, overlap conflicts and
    requests exceeding known balance."""
    return json.dumps(_pto(load_hr(path), _as_of(as_of)), default=str)


def training_alerts(path: str, as_of: str = "",
                    expiring_within_days: int = 60) -> str:
    """Expired and soon-expiring training/certification records."""
    return json.dumps(_training(load_hr(path), _as_of(as_of),
                                expiring_within_days), default=str)


def workforce_analytics(path: str, as_of: str = "") -> str:
    """Headcount by department/location, hires/terminations and
    trailing-12-month turnover with method."""
    return json.dumps(_analytics(load_hr(path), _as_of(as_of)), default=str)


try:
    from langchain_core.tools import tool

    analyze_hr = tool(analyze_hr)
    employee_directory = tool(employee_directory)
    pto_status = tool(pto_status)
    training_alerts = tool(training_alerts)
    workforce_analytics = tool(workforce_analytics)
except ImportError:
    pass

TOOLS = [analyze_hr, employee_directory, pto_status, training_alerts,
         workforce_analytics]
