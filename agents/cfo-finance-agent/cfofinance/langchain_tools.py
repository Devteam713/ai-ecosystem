"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the sibling agents)."""
from __future__ import annotations

import json

from .alerts import alerts as _alerts
from .forecast import forecast_13_week as _forecast
from .forecast import parse_one_offs
from .ingest import load_dataset
from .report import analyze
from .runway import burn_and_runway

SYSTEM_PROMPT = """You are the CFO finance agent. You analyze corporate
financials (P&L, balance sheet, cash flow) that the user supplies as
CSV/JSON. This is company finance, not personal finance.
- Always cite coverage first: periods, fields present, fields missing.
  A figure whose inputs are missing is unavailable - quote the reason,
  never estimate, assume zero, or invent it.
- Keep burn bases separate (net cash vs operating vs P&L accrual) and
  name the basis and trailing window for every runway number. If burn
  is <= 0, say the company is not burning cash on that basis; do not
  quote an infinite or made-up runway.
- The 13-week forecast is a planning estimate: restate its assumptions
  (starting cash, weekly inflow/outflow and whether they were explicit
  or derived proxies, growth, one-offs) every time you quote it.
- Budget variance: state favorable/unfavorable by field direction
  (revenue above budget is favorable; cogs/opex above budget is not).
- LTV requires a stated churn assumption and CAC requires new
  customers; if the tool marks them unavailable, say so.
- Alerts are prompts to investigate with stated thresholds, not
  diagnoses. Mention checks that could not run and why.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; never present sample numbers as real results.
- You do not move money, pay bills, file taxes, or give regulated
  accounting/tax/investment advice; you compute and explain."""


def analyze_financials(path: str) -> str:
    """Full CFO analysis of a CSV/JSON financials file: statements,
    runway, variance, unit economics, break-even, forecast, alerts."""
    return json.dumps(analyze(load_dataset(path)), default=str)


def runway_report(path: str, window: int = 3) -> str:
    """Burn rate and runway by basis over a trailing window of months."""
    return json.dumps(burn_and_runway(load_dataset(path), window=window),
                      default=str)


def cash_forecast_13_week(path: str, starting_cash: float = 0.0,
                          weekly_inflow: float = 0.0,
                          weekly_outflow: float = 0.0,
                          one_offs: str = "") -> str:
    """13-week rolling cash forecast estimate. Zero starting_cash /
    inflow / outflow means derive from the dataset (assumptions are
    echoed in the output). one_offs: 'week:amount,week:amount'."""
    ds = load_dataset(path)
    return json.dumps(_forecast(
        ds,
        starting_cash=starting_cash or None,
        weekly_inflow=weekly_inflow or None,
        weekly_outflow=weekly_outflow or None,
        one_offs=parse_one_offs(one_offs or None)), default=str)


def finance_alerts(path: str) -> str:
    """Threshold alerts: low runway, margin compression, revenue
    decline, negative FCF, current ratio < 1, unfavorable variance."""
    return json.dumps(_alerts(load_dataset(path)), default=str)


try:
    from langchain_core.tools import tool

    analyze_financials = tool(analyze_financials)
    runway_report = tool(runway_report)
    cash_forecast_13_week = tool(cash_forecast_13_week)
    finance_alerts = tool(finance_alerts)
except ImportError:
    pass

TOOLS = [analyze_financials, runway_report, cash_forecast_13_week,
         finance_alerts]
