"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as Business Analytics)."""
from __future__ import annotations

import json
from datetime import date

from .abtest import abtest_from_dataset, required_sample_size
from .abtest import two_proportion_ztest as _ztest
from .budget import recommend_budget as _recommend_budget
from .calendar import calendar_report as _calendar_report
from .funnel import funnel_report as _funnel_report
from .ingest import load_dataset, parse_date
from .metrics import campaign_summary
from .report import analyze

SYSTEM_PROMPT = """You are the marketing agent. You analyze campaign,
calendar and A/B-test exports (CSV/JSON) that the user supplies.
- Always cite coverage first: rows, date range, mapped fields, and missing
  fields. A metric whose input field is missing is unavailable - say so
  with the reason, never estimate or invent it.
- CAC needs a new_customers field; conversions are not new customers.
  CPA (spend/conversions) is not CAC. ROAS needs revenue.
- Budget allocations are model estimates (diminishing-returns power
  curve): state the model, which channels had fitted vs ASSUMED
  elasticity, and the caveats. Never promise the predicted outcome.
- A/B results: report rates, difference, p-value, alpha and the verdict
  together; note the no-peeking assumption. Not significant means the
  difference is consistent with chance, not that there is no effect.
- Funnels from campaign totals are aggregate, not person-level tracking.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real results.
- If headers don't map, ask for the column meanings or an explicit
  --map field=column mapping instead of guessing."""


def analyze_campaigns(path: str, mapping: str = "",
                      budget: float = 0) -> str:
    """Full analysis (coverage, totals, channel/campaign efficiency,
    funnel, budget model if budget > 0) of a CSV/JSON campaign export.
    mapping: optional 'spend=col,date=col'."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(analyze(ds, budget=budget or None), default=str)


def channel_metrics(path: str, mapping: str = "") -> str:
    """Campaign summary: totals + CTR/CPC/CPM/CPA/CAC/ROAS overall, by
    channel, by campaign, and monthly."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(campaign_summary(ds), default=str)


def recommend_budget(path: str, budget: float,
                     assumed_elasticity: float = 0.7) -> str:
    """Budget allocation across channels by marginal return under a
    labeled diminishing-returns model (estimate, with caveats)."""
    ds = load_dataset(path)
    return json.dumps(_recommend_budget(
        ds, budget, assumed_elasticity=assumed_elasticity), default=str)


def funnel_report(path: str) -> str:
    """Funnel conversion from stage+count data, else aggregate
    impressions -> clicks -> conversions."""
    ds = load_dataset(path)
    return json.dumps(_funnel_report(ds), default=str)


def content_calendar(path: str, reference_date: str = "") -> str:
    """Content-calendar report: cadence by channel, upcoming/overdue vs
    reference_date (YYYY-MM-DD, default today), longest gap."""
    ds = load_dataset(path)
    ref = parse_date(reference_date) if reference_date else None
    if reference_date and ref is None:
        raise ValueError(f"bad reference_date {reference_date!r}")
    return json.dumps(_calendar_report(ds, today=ref or date.today()),
                      default=str)


def ab_test(a_visitors: int, a_conversions: int,
            b_visitors: int, b_conversions: int,
            alpha: float = 0.05) -> str:
    """Two-proportion z-test: rates, lift, z, p-value, CI, verdict."""
    return json.dumps(_ztest(a_visitors, a_conversions,
                             b_visitors, b_conversions, alpha=alpha),
                      default=str)


def ab_test_file(path: str, alpha: float = 0.05) -> str:
    """Two-proportion z-test from a variant/visitors/conversions file."""
    ds = load_dataset(path)
    return json.dumps(abtest_from_dataset(ds, alpha=alpha), default=str)


def sample_size(baseline_rate: float, mde_relative: float,
                alpha: float = 0.05, power: float = 0.8) -> str:
    """Visitors per variant needed to detect a relative lift (planning
    estimate, normal approximation)."""
    return json.dumps(required_sample_size(
        baseline_rate, mde_relative, alpha=alpha, power=power),
        default=str)


try:
    from langchain_core.tools import tool

    analyze_campaigns = tool(analyze_campaigns)
    channel_metrics = tool(channel_metrics)
    recommend_budget = tool(recommend_budget)
    funnel_report = tool(funnel_report)
    content_calendar = tool(content_calendar)
    ab_test = tool(ab_test)
    ab_test_file = tool(ab_test_file)
    sample_size = tool(sample_size)
except ImportError:
    pass

TOOLS = [analyze_campaigns, channel_metrics, recommend_budget,
         funnel_report, content_calendar, ab_test, ab_test_file,
         sample_size]
