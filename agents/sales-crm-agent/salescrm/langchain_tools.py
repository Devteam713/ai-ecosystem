"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json
from datetime import date

from .core import followups as _followups
from .core import score_leads, weighted_forecast, deal_velocity
from .ingest import load_dataset, parse_date
from .report import analyze

SYSTEM_PROMPT = """You are the sales CRM agent. You work on CSV/JSON
deal/lead exports (or a local JSON store) that the user supplies.
- Always cite coverage first: rows, mapped fields, missing fields, and
  the as-of date. A metric whose inputs are missing is unavailable -
  say so with the reason, never estimate or invent it.
- Lead scores are rule-based, not a model: quote the component
  breakdown and any missing inputs that scored 0.
- Weighted forecast and pipeline velocity are estimates: state the
  probability basis (supplied vs stage default) and the formula inputs.
- Stage conversion is a current-stage snapshot, not a historical
  funnel, unless stage-history data was supplied. Say which.
- Follow-up and stale lists only cover deals that have the relevant
  dates; report how many open deals lack them.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; never present sample numbers as real pipeline.
- If headers don't map, ask for the column meanings or an explicit
  --map field=column mapping instead of guessing."""


def _as_of(raw):
    return parse_date(raw) if raw else date.today()


def analyze_pipeline(path: str, as_of: str = "", mapping: str = "") -> str:
    """Full CRM analysis (coverage, pipeline, forecast, velocity, scores,
    follow-ups, stale, conversion) of a CSV/JSON file."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(analyze(ds, _as_of(as_of)), default=str)


def score_open_leads(path: str, as_of: str = "",
                     min_score: float = 0) -> str:
    """Rule-based lead scores for open deals, with component breakdowns."""
    ds = load_dataset(path)
    return json.dumps(score_leads(ds.deals, _as_of(as_of),
                                  min_score=min_score or None),
                      default=str)


def forecast_pipeline(path: str) -> str:
    """Weighted forecast + deal velocity (labeled estimates, with basis)."""
    ds = load_dataset(path)
    return json.dumps({"weighted_forecast": weighted_forecast(ds.deals),
                       "deal_velocity": deal_velocity(ds.deals)},
                      default=str)


def followup_list(path: str, as_of: str = "") -> str:
    """Follow-ups due now and upcoming, plus open deals with no date."""
    ds = load_dataset(path)
    return json.dumps(_followups(ds.deals, _as_of(as_of)), default=str)


try:
    from langchain_core.tools import tool

    analyze_pipeline = tool(analyze_pipeline)
    score_open_leads = tool(score_open_leads)
    forecast_pipeline = tool(forecast_pipeline)
    followup_list = tool(followup_list)
except ImportError:
    pass

TOOLS = [analyze_pipeline, score_open_leads, forecast_pipeline,
         followup_list]
