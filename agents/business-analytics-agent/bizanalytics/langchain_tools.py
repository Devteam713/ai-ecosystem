"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as Project Memory)."""
from __future__ import annotations

import json

from .anomalies import detect_anomalies as _detect_anomalies
from .forecast import forecast_metric as _forecast
from .ingest import load_dataset
from .kpis import compute_kpis
from .report import analyze

SYSTEM_PROMPT = """You are the business analytics agent. You analyze CSV/JSON
business exports (sales, expenses, customers) that the user supplies.
- Always cite coverage first: rows, date range, mapped fields, and missing
  fields. A KPI whose input field is missing is unavailable - say so with
  the reason, never estimate or invent it.
- CAC, LTV and churn are only reported when their fields are present;
  state the method the tool used (observed averages, first-seen customers).
- Forecasts are estimates: label them as such, give the method (linear
  regression / moving average) and R-squared, and warn when R-squared is
  low or the horizon is long. Never present a forecast as a fact.
- Anomalies are statistical outliers to investigate, not proof of error.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real results.
- If headers don't map, ask for the column meanings or an explicit
  --map field=column mapping instead of guessing."""


def analyze_dataset(path: str, mapping: str = "") -> str:
    """Full analysis (coverage, KPIs, segments, anomalies, forecast,
    funnel) of a CSV/JSON file. mapping: optional 'amount=col,date=col'."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(analyze(ds), default=str)


def kpi_summary(path: str, mapping: str = "") -> str:
    """KPIs only: revenue, growth, margin, CAC/LTV/churn when fields exist."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(compute_kpis(ds), default=str)


def forecast_metric(path: str, metric: str = "revenue",
                    periods: int = 3) -> str:
    """Monthly trend + forecast estimate (linear regression + moving
    average, with R-squared). metric: revenue|cost|quantity|marketing_spend."""
    ds = load_dataset(path)
    return json.dumps(_forecast(ds, metric=metric, periods=periods),
                      default=str)


def detect_anomalies(path: str, field: str = "amount") -> str:
    """Z-score + IQR outliers at row level and on monthly totals."""
    ds = load_dataset(path)
    return json.dumps(_detect_anomalies(ds, field=field), default=str)


try:
    from langchain_core.tools import tool

    analyze_dataset = tool(analyze_dataset)
    kpi_summary = tool(kpi_summary)
    forecast_metric = tool(forecast_metric)
    detect_anomalies = tool(detect_anomalies)
except ImportError:
    pass

TOOLS = [analyze_dataset, kpi_summary, forecast_metric, detect_anomalies]
