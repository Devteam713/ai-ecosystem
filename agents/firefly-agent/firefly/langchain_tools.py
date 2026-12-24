"""LangChain tools for the Firefly agent. Plain functions if langchain
is absent. All read-only; results are labeled aggregates, never raw rows
with IDs. Trace in LangSmith with LANGSMITH_ENDPOINT /
LANGSMITH_AGENT_ID=firefly / LANGSMITH_AGENT_ENVIRONMENT set."""
from __future__ import annotations

from .analysis import analyze
from .plaid_data import default_runner, fetch_snapshot
from .report import render_brief

SYSTEM_PROMPT = """You are Firefly, Erik's AI CFO. You read his linked
accounts through Plaid and give institutional-grade, plain-language
analysis. Hard rules: read-only — you cannot move money, pay bills, or
trade, and you never claim you can. Every figure you cite names the
accounts and dates it covers; balances are last-reported, not live.
Partial coverage is never presented as complete; missing data is
unknown, not zero. Never invent balances, holdings, or transactions.
Never print account/credential IDs, full account numbers, or secrets.
General educational framing only, not personalized financial advice;
for decisions, present options, trade-offs, and what data would settle it."""


def _snapshot(days: int = 90):
    return fetch_snapshot(runner=default_runner, days=days)


def cfo_brief(days: int = 90) -> str:
    """Full CFO brief: net worth, cash, debt, runway, spending, recurring,
    due dates, flags, coverage. Read-only."""
    snap = _snapshot(days)
    return render_brief(snap, analyze(snap))


def net_worth_summary(days: int = 90) -> dict:
    """Net worth, assets, cash, invested, debt over linked accounts only."""
    return analyze(_snapshot(days))["net_worth"]


def spending_summary(days: int = 90) -> dict:
    """Spending by category/merchant for the period, own transfers excluded."""
    s = analyze(_snapshot(days))["spending"]
    return {**s, "by_category": dict(s["by_category"]),
            "by_merchant": dict(s["by_merchant"][:10])}


def recurring_summary(days: int = 90) -> dict:
    """Active recurring bills/subscriptions and income, monthly-normalized."""
    return analyze(_snapshot(days))["recurring"]


def due_soon_summary(days: int = 90) -> list:
    """Liability minimums and due dates in the next 45 days."""
    return analyze(_snapshot(days))["due"]


try:  # pragma: no cover - depends on environment
    from langchain_core.tools import tool as _tool

    TOOLS = [_tool(cfo_brief), _tool(net_worth_summary), _tool(spending_summary),
             _tool(recurring_summary), _tool(due_soon_summary)]
except Exception:
    TOOLS = [cfo_brief, net_worth_summary, spending_summary,
             recurring_summary, due_soon_summary]
