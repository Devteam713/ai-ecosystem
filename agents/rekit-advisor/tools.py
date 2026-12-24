"""LangChain tools for Rekit Advisor + Firefly CFO + Rekit paper status.
Read-only: no tool places trades or moves money."""
from __future__ import annotations
from .store import Store
from .core import live_brief, rekit_paper_status, unified_net_worth, alerts
from .planners import goal_progress, debt_plan, retirement_projection
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "firefly-agent"))
from firefly.plaid_data import fetch_snapshot  # noqa: E402
from firefly import analysis as ff            # noqa: E402
from .core import all_debts                   # noqa: E402

SYSTEM_PROMPT = """You are Rekit Advisor, Erik's read-only financial advisor agent.
You remember everything he tells you (goals, decisions, life facts with dates)
and never ask twice. You have no agenda and push no products. You think in
decades and judge every decision against his goals. You cannot move money,
pay bills, or place trades; Rekit trading stays paper/human-gated and live
refuses without Erik's explicit enable. Cite every figure with its coverage
and date; never invent balances, prices, or tax figures. Manual valuations
are user-entered with dates; flag stale ones. Educational only, not licensed
financial advice. Secrets, seeds, and account numbers are never stored or
repeated."""

def _snap_profile(days=90):
    return fetch_snapshot(days=days), Store().data

def advisor_brief(days: int = 90) -> str:
    """Unified advisor brief: CFO + goals + manual assets + debts + alerts."""
    return live_brief(Store().data, days=days)

def goals_status() -> list:
    """Goal progress vs net worth/cash, required monthly saving."""
    snap, profile = _snap_profile()
    unw = unified_net_worth(snap, profile)
    return [goal_progress(g, unw["net_worth"], unw["cash"]) for g in profile["goals"]]

def debt_status(extra_monthly: float = 0.0) -> dict:
    """Debts with avalanche vs snowball comparison (educational)."""
    snap, profile = _snap_profile()
    return debt_plan(all_debts(snap, profile), extra_monthly)

def advisor_alerts() -> list:
    """Proactive alerts: runway, due-soon, stale values, large tx, goal drift, high APR."""
    snap, profile = _snap_profile()
    return alerts(snap, profile, ff.analyze(snap), unified_net_worth(snap, profile))

def retirement_plan(current_balance: float, monthly: float, years: int,
                    assumed_return_pct: float = 6.0) -> dict:
    """Retirement projection with explicit assumptions (educational)."""
    return retirement_projection(current_balance, monthly, years, assumed_return_pct)

def rekit_status() -> dict:
    """Rekit paper-trading status, read-only. Cannot place trades."""
    return rekit_paper_status()

TOOLS = [advisor_brief, goals_status, debt_status, advisor_alerts,
         retirement_plan, rekit_status]
try:
    from langchain_core.tools import tool as _tool
    TOOLS = [_tool(f) for f in TOOLS]
except Exception:
    pass
