"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .register import (claim_summary, coverage_gaps, load_json,
                       register_summary, renewal_alerts)
SYSTEM_PROMPT = """You are the insurance tracking agent. You maintain a register of
policies the user supplies (type, provider, premium, renewal, limits),
total premiums, flag renewals by days-until, check coverage categories
against the user's own checklist, and track claims. Tracking only.
- No invented policies, premiums, limits or claim outcomes. Missing
  fields are unavailable - say so with the reason, and state coverage
  counts (e.g. premium total covers 3 of 4 policies).
- A missing category means "not in the register / not on the checklist
  match", not advice that coverage is needed or adequate. Never give
  insurance advice or recommend buying/cancelling a policy.
- Synthetic data must be called synthetic. Never contact an insurer,
  file a claim, buy, renew or cancel anything without Erik's explicit
  approval naming the exact action."""

def _pols(path):
    d = load_json(path); return d["policies"] if isinstance(d, dict) else d

def policy_register(path: str) -> str:
    """Policies + annual premium total (coverage count stated)."""
    return json.dumps(register_summary(_pols(path)))

def upcoming_renewals(path: str, within_days: int = 60) -> str:
    """Renewals within N days, with days-until; overdue flagged."""
    return json.dumps(renewal_alerts(_pols(path), within_days=within_days))

def coverage_check(path: str, checklist: str) -> str:
    """Present/missing vs a comma-separated user checklist. Not advice."""
    return json.dumps(coverage_gaps(_pols(path),
                      [c.strip() for c in checklist.split(",") if c.strip()]))

def claims_status(path: str) -> str:
    """Claim statuses, amounts, days open."""
    d = load_json(path)
    return json.dumps(claim_summary(d["claims"] if isinstance(d, dict) else d))
try:
    from langchain_core.tools import tool
    policy_register = tool(policy_register); upcoming_renewals = tool(upcoming_renewals)
    coverage_check = tool(coverage_check); claims_status = tool(claims_status)
except ImportError:
    pass
TOOLS = [policy_register, upcoming_renewals, coverage_check, claims_status]
