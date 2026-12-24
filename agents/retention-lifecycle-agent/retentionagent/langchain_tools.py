"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_rows
from .core import cohort_retention as _cohorts, churn_risk as _risk, lifecycle as _life
from .winback import winback_drafts as _winback

SYSTEM_PROMPT = """You are the retention/lifecycle agent. You analyze customer
activity data the user supplies (CSV/JSON): cohort retention tables,
recency/frequency churn-risk flags, lifecycle segments and winback
campaign drafts.
- Risk flags are transparent rules on supplied dates, not predictions.
  State the as-of date and thresholds every time.
- Winback output is DRAFTS ONLY, approval-gated. You never send email,
  SMS or push, and must never claim a message was sent. A named human
  approver is required before a draft is even marked ready for manual
  sending outside this tool.
- Missing customer/date fields make the affected output unavailable;
  never invent customers, activity or revenue.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""


def cohort_retention(path: str) -> str:
    """Cohort retention table from supplied customer activity CSV/JSON."""
    return json.dumps(_cohorts(load_rows(path)), default=str)

def lifecycle_segments(path: str, as_of: str = "") -> str:
    """Lifecycle segments (new/active/loyal/at_risk/dormant), rules stated."""
    return json.dumps(_life(load_rows(path), as_of=as_of or None), default=str)

def churn_risk_flags(path: str, as_of: str = "") -> str:
    """Recency/frequency churn-risk flags; no probability claimed."""
    return json.dumps(_risk(load_rows(path), as_of=as_of or None), default=str)

def winback_draft(path: str, segment: str = "dormant",
                  approved_by: str = "") -> str:
    """Winback DRAFT for a segment. Approval-gated; never sends anything."""
    return json.dumps(_winback(load_rows(path), segment=segment,
                               approved_by=approved_by or None), default=str)

try:
    from langchain_core.tools import tool

    cohort_retention = tool(cohort_retention)
    lifecycle_segments = tool(lifecycle_segments)
    churn_risk_flags = tool(churn_risk_flags)
    winback_draft = tool(winback_draft)
except ImportError:
    pass

TOOLS = [cohort_retention, lifecycle_segments, churn_risk_flags, winback_draft]
