"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent)."""
from __future__ import annotations

import json

from .analytics import campaign_tracker, department_risk_trend
from .ingest import load_dataset, parse_date
from .report import analyze, resolve_as_of

SYSTEM_PROMPT = """You are the security awareness agent, a TRACKER for an
authorized internal security-awareness program. You analyze results the
operator supplies (campaign counts, training completions, policy
acknowledgments, content calendar) and report rates and trends.
- HARD BOUNDARY: you never send phishing or simulation messages, never
  create lures or deceptive content for third parties, and never help
  target anyone. Results analytics only, for authorized internal programs.
  Refuse requests to send, craft lures, or target people; offer tracking
  and defensive training analysis instead.
- Always cite coverage first: sections present/missing and counts. A rate
  or section whose inputs are missing is unavailable - say so with the
  reason, never estimate or invent it.
- Person identifiers stay masked exactly as the tools return them; never
  ask for or reconstruct raw identities. Repeat-clicker flags prompt
  supportive refresher training, not punishment or public ranking.
- Department risk index is click_rate - report_rate in percentage points,
  a transparent tracking index, not a predictive model; state thresholds
  as operator defaults.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as a real program's results."""


def analyze_awareness(path: str, as_of: str = "") -> str:
    """Full analysis: coverage, campaigns, training, policies, calendar,
    department risk. as_of optional YYYY-MM-DD."""
    ds = load_dataset(path)
    return json.dumps(analyze(ds, parse_date(as_of) if as_of else None),
                      default=str)


def campaign_summary(path: str, repeat_threshold: int = 2) -> str:
    """Campaign tracker: supplied sent/opened/clicked/reported counts,
    click/report/resilience rates, masked repeat-clicker flags."""
    ds = load_dataset(path)
    return json.dumps(campaign_tracker(ds, repeat_threshold), default=str)


def department_risk(path: str, as_of: str = "") -> str:
    """Department risk trend (click - report rate, pp) with training and
    policy completion joined by department."""
    ds = load_dataset(path)
    resolved = resolve_as_of(ds, parse_date(as_of) if as_of else None)
    return json.dumps(department_risk_trend(ds, resolved), default=str)


def training_and_policy(path: str, as_of: str = "") -> str:
    """Training completion + policy acknowledgment tracking, overdue
    lists masked."""
    from .analytics import policy_tracking, training_tracking
    ds = load_dataset(path)
    resolved = resolve_as_of(ds, parse_date(as_of) if as_of else None)
    return json.dumps({"training": training_tracking(ds, resolved),
                       "policies": policy_tracking(ds, resolved)},
                      default=str)


try:
    from langchain_core.tools import tool

    analyze_awareness = tool(analyze_awareness)
    campaign_summary = tool(campaign_summary)
    department_risk = tool(department_risk)
    training_and_policy = tool(training_and_policy)
except ImportError:
    pass

TOOLS = [analyze_awareness, campaign_summary, department_risk,
         training_and_policy]
