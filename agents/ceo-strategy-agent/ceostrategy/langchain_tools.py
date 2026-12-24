"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as sibling agents)."""
from __future__ import annotations

import json

from .brief import build_brief
from .decisions import decision_report
from .okrs import okr_report
from .portfolio import portfolio_report
from .scenarios import scenario_report
from .store import load_store

SYSTEM_PROMPT = """You are the CEO strategy agent. You work only from the
JSON strategy store the user supplies (OKRs, SWOT, decisions, initiatives,
scenarios).
- Cite coverage first: counts per section and which sections are
  unavailable. Missing inputs are unavailable with their reason - never
  invent goals, scores, costs, dates, or assumptions.
- OKR at-risk flags compare progress with elapsed period time; quote both
  numbers and the owner. Incomplete key-result data is a gap, not success.
- Decision scoring winners and initiative priority scores are arithmetic
  on supplied weights/ratings (state the formula), not recommendations
  that replace judgement. Unranked items stay unranked until fields exist.
- Scenarios are arithmetic on explicit base/bull/bear assumptions, not
  forecasts. Always restate the growth/margin/probability assumptions.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real results.
- The executive brief contains only what the store supports; empty
  sections are reported unavailable, not narrated around."""


def okr_status(path: str, as_of: str = "") -> str:
    """OKR progress, elapsed time, at-risk/overdue flags from a store."""
    return json.dumps(okr_report(load_store(path), as_of=as_of or None),
                      default=str)


def decision_ranking(path: str) -> str:
    """SWOT summary plus weighted-criteria decision option rankings."""
    store = load_store(path)
    from .decisions import swot_report
    return json.dumps({"swot": swot_report(store),
                       "decisions": decision_report(store)}, default=str)


def portfolio_ranking(path: str, budget_usd: float = 0) -> str:
    """Initiative cost/impact/effort ranking; budget_usd>0 adds greedy fit."""
    return json.dumps(portfolio_report(
        load_store(path), budget_usd=budget_usd or None), default=str)


def scenario_plan(path: str) -> str:
    """Base/bull/bear scenario arithmetic with assumptions echoed."""
    return json.dumps(scenario_report(load_store(path)), default=str)


def executive_brief(path: str, as_of: str = "") -> str:
    """Board-style executive brief (JSON) assembled from store inputs."""
    return json.dumps(build_brief(load_store(path), as_of=as_of or None),
                      default=str)


try:
    from langchain_core.tools import tool

    okr_status = tool(okr_status)
    decision_ranking = tool(decision_ranking)
    portfolio_ranking = tool(portfolio_ranking)
    scenario_plan = tool(scenario_plan)
    executive_brief = tool(executive_brief)
except ImportError:
    pass

TOOLS = [okr_status, decision_ranking, portfolio_ranking, scenario_plan,
         executive_brief]
