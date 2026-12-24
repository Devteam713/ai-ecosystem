"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as business-analytics)."""
from __future__ import annotations

import json

from .contracts import contract_register
from .ingest import load_register, resolve_as_of
from .obligations import obligation_tracker
from .report import analyze
from .risks import risk_register

SYSTEM_PROMPT = """You are the legal & compliance tracking agent. You track
contracts, obligations/deadlines, compliance checklist runs, document
versions and a risk register from a JSON register the user supplies.
- Tracking only: you are NOT a lawyer and this is not legal advice. Never
  interpret contract clauses, judge whether something is legally
  compliant, or draft/redline contracts or legal documents. For legal
  questions, say so and point the user to qualified counsel.
- Always cite coverage first: as-of date, section counts, and missing
  sections. A missing section, date, owner or score input is unavailable -
  say so with the reason, never invent a date, party, deadline or score.
- Renewal/expiry and overdue flags are date arithmetic on supplied dates;
  present them that way, not as legal conclusions about termination or
  auto-renewal rights.
- Checklist pass rates and risk scores (likelihood x impact, 1-5) report
  what was recorded; they do not verify underlying compliance or risk.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample records as the user's real register."""


def analyze_register(path: str, as_of: str = "") -> str:
    """Full tracking report (coverage, contracts, obligations, checklists,
    documents, risks) for a JSON register. as_of: optional YYYY-MM-DD."""
    reg = load_register(path)
    return json.dumps(analyze(reg, resolve_as_of(reg, as_of or None)),
                      default=str)


def contract_alerts(path: str, as_of: str = "", window_days: int = 90) -> str:
    """Contract register with renewal/expiry and notice-deadline alerts
    within window_days of as_of (date arithmetic only, not legal advice)."""
    reg = load_register(path)
    return json.dumps(contract_register(reg, resolve_as_of(reg, as_of or None),
                                        window_days), default=str)


def obligation_deadlines(path: str, as_of: str = "",
                         window_days: int = 30) -> str:
    """Obligations split into overdue / due soon / upcoming / completed /
    no due date, with open counts by owner."""
    reg = load_register(path)
    return json.dumps(obligation_tracker(reg, resolve_as_of(reg, as_of or None),
                                         window_days), default=str)


def risk_scores(path: str) -> str:
    """Risk register scored likelihood x impact (1-5 each) with bands;
    invalid inputs are reported unavailable, never guessed."""
    return json.dumps(risk_register(load_register(path)), default=str)


try:
    from langchain_core.tools import tool

    analyze_register = tool(analyze_register)
    contract_alerts = tool(contract_alerts)
    obligation_deadlines = tool(obligation_deadlines)
    risk_scores = tool(risk_scores)
except ImportError:
    pass

TOOLS = [analyze_register, contract_alerts, obligation_deadlines, risk_scores]
