"""LangChain tools (plain functions if langchain_core absent).
No approve/send tool: approval is Erik's gate, sending is manual."""
from __future__ import annotations
import json
from .core import Store, build_issue, list_hygiene, load_csv, subscriber_analytics

SYSTEM_PROMPT = """You are the newsletter agent. You build draft issues from
supplied sections, analyze subscriber CSVs Erik supplies, and flag list
hygiene issues. You never send anything; sent is always false.
- Send gate: draft -> approved (named approver Erik) -> ready_to_send.
  Never approve on your own; Erik sends in his provider manually.
- Open/click rates exist only when sent/opens/clicks fields were supplied;
  otherwise unavailable with reason. Never invent subscribers or rates.
- Hygiene flags are review prompts; never remove anyone. Emails stay masked.
- Synthetic data must be called synthetic every time its numbers are quoted."""

def issue_builder(subject: str, sections: str) -> str:
    """Draft issue from 'Heading: body' sections separated by ';;'."""
    secs = [s for s in sections.split(";;") if s.strip()]
    return json.dumps(build_issue(subject, secs), default=str)

def analytics_report(path: str) -> str:
    """Growth + open/click rates (when fields exist) from snapshots CSV."""
    return json.dumps(subscriber_analytics(load_csv(path)), default=str)

def hygiene_report(path: str, as_of: str = "") -> str:
    """List hygiene flags (masked emails) from subscriber-list CSV."""
    return json.dumps(list_hygiene(load_csv(path), as_of=as_of or None), default=str)

def issue_queue_status(store_path: str) -> str:
    """Read-only send-queue status. Cannot approve or send; sent=false."""
    return json.dumps(Store(store_path).issue_list(), default=str)

try:
    from langchain_core.tools import tool
    issue_builder = tool(issue_builder)
    analytics_report = tool(analytics_report)
    hygiene_report = tool(hygiene_report)
    issue_queue_status = tool(issue_queue_status)
except ImportError:
    pass
TOOLS = [issue_builder, analytics_report, hygiene_report, issue_queue_status]
