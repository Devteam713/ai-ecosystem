"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, same pattern as product-manager-agent)."""
from __future__ import annotations

import json

from .core import exit_readiness, load_store, roster_summary, triage
from .report import build_report

SYSTEM_PROMPT = """You are the beta program agent. You work from a JSON beta store the
user supplies (testers, waves, feedback, exit criteria).
- Tester PII is always masked (initials + masked email). Never output a
  tester's full name or email, even if it is in the store.
- Sentiment is only what was supplied; untagged feedback stays untagged.
  Never infer sentiment from text.
- Bug severity = impact x frequency (1-5 each); missing either means
  severity is unavailable, never defaulted.
- You never send invites and never execute a beta exit: readiness is
  reported for a named human's decision, and wave capacity is enforced.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as a real beta's state."""

def beta_report(store_path: str) -> str:
    """Full beta report (masked roster, waves, triage, exit criteria)."""
    return json.dumps(build_report(load_store(store_path)), default=str)


def masked_roster(store_path: str) -> str:
    """Tester roster with PII masked, plus cohort/wave fill."""
    return json.dumps(roster_summary(load_store(store_path)), default=str)


def feedback_triage(store_path: str) -> str:
    """Feedback triage: category/status/supplied-sentiment counts and
    bug severity bands."""
    return json.dumps(triage(load_store(store_path)), default=str)


def beta_exit_readiness(store_path: str) -> str:
    """Exit-criteria readiness for a human decision; exit is never
    executed by this tool."""
    return json.dumps(exit_readiness(load_store(store_path)), default=str)

try:
    from langchain_core.tools import tool

    beta_report = tool(beta_report)
    masked_roster = tool(masked_roster)
    feedback_triage = tool(feedback_triage)
    beta_exit_readiness = tool(beta_exit_readiness)
except ImportError:
    pass

TOOLS = [beta_report, masked_roster, feedback_triage, beta_exit_readiness]
