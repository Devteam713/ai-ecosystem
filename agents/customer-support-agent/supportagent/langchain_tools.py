"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents).

There is intentionally NO send/approve tool for an LLM to call:
drafting is allowed, approval is a named human's act in the CLI, and
sending does not exist in this codebase at all.
"""
from __future__ import annotations

import json

from .analytics import csat_analytics, resolution_analytics
from .escalation import escalation_report
from .ingest import load_dataset
from .queue import build_queue
from .report import analyze
from .responses import draft_response

SYSTEM_PROMPT = """You are the customer support agent. You work on CSV/JSON
ticket exports the user supplies.
- Always cite coverage first: rows, mapped fields, missing fields. A
  metric whose input is missing (CSAT, timestamps, priority) is
  unavailable - say so with the reason, never estimate or invent it.
- Queue order and SLA breach/at-risk flags come from the stated SLA
  policy; name the policy hours when you quote a breach.
- Category suggestions are keyword rules: quote the matched keywords,
  and call no-match tickets uncategorized rather than forcing a label.
- Canned responses are DRAFTS ONLY. Never send, never claim to have
  sent, and never approve your own draft. Every draft stays
  pending_approval until a named human approves it outside this chat;
  even approval does not send - a human sends via their own system.
- Escalation flags are advice for a human lead, not actions taken.
- CSAT describes only customers who responded; state the response count.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; never present sample numbers as real customers."""


def analyze_tickets(path: str, now: str = "") -> str:
    """Full analysis: coverage, queue, categories, CSAT, times, escalations."""
    ds = load_dataset(path)
    return json.dumps(analyze(ds, now=now or None), default=str)


def queue_summary(path: str, now: str = "") -> str:
    """Open queue in priority order with SLA breach/at-risk flags."""
    ds = load_dataset(path)
    return json.dumps(build_queue(ds, now=now or None), default=str)


def csat_and_times(path: str) -> str:
    """CSAT tracking plus resolution / first-response time analytics."""
    ds = load_dataset(path)
    return json.dumps({"csat": csat_analytics(ds),
                       **resolution_analytics(ds)}, default=str)


def draft_canned_response(path: str, ticket_id: str, template_id: str) -> str:
    """Draft a canned response for a ticket. Draft ONLY: status stays
    pending_approval, sent is always false, approval is a human's act."""
    ds = load_dataset(path)
    row = next((r for r in ds.rows if str(r.get("ticket_id")) == ticket_id),
               None)
    if row is None:
        return json.dumps({"available": False,
                           "reason": f"ticket_id {ticket_id!r} not found"})
    return json.dumps(draft_response(row, template_id), default=str)


def escalation_flags(path: str, now: str = "") -> str:
    """Escalation-rule flags for human review (nothing auto-escalated)."""
    ds = load_dataset(path)
    return json.dumps(escalation_report(ds, now=now or None), default=str)


try:
    from langchain_core.tools import tool

    analyze_tickets = tool(analyze_tickets)
    queue_summary = tool(queue_summary)
    csat_and_times = tool(csat_and_times)
    draft_canned_response = tool(draft_canned_response)
    escalation_flags = tool(escalation_flags)
except ImportError:
    pass

TOOLS = [analyze_tickets, queue_summary, csat_and_times,
         draft_canned_response, escalation_flags]
