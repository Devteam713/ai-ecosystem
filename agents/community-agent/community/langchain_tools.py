"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from .core import load_rows, member_analytics, engagement_report

SYSTEM_PROMPT = """You are the community agent. You analyze member/engagement exports the user supplies and manage approval-gated queues.
- Moderation: record approve/reject decisions only with a named human approver; never execute or claim a ban/removal/post.
- Announcements move draft -> approved -> scheduled; nothing auto-posts, ever.
- Churn figure is a labeled proxy (left over average members), not a cohort churn rate - say so.
- Missing fields are unavailable with the reason, never invented.
- Synthetic/example data must be called synthetic every time its numbers are quoted."""

def member_analytics_csv(text: str) -> str:
    """Growth/active-ratio/churn-proxy from CSV or JSON export text."""
    return json.dumps(member_analytics(load_rows(text)))

def engagement_report_csv(text: str) -> str:
    """Engagement totals/per-post from CSV or JSON export text."""
    return json.dumps(engagement_report(load_rows(text)))

try:
    from langchain_core.tools import tool
    member_analytics_csv = tool(member_analytics_csv)
    engagement_report_csv = tool(engagement_report_csv)
except ImportError:
    pass

TOOLS = [member_analytics_csv, engagement_report_csv]
