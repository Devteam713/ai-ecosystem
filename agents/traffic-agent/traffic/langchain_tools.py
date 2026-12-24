"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .anomalies import daily_anomalies as _anomalies
from .attribution import attribution as _attribution
from .funnel import funnel as _funnel
from .ingest import load_dataset
from .metrics import compute_metrics
from .report import analyze

SYSTEM_PROMPT = """You are the traffic agent. You analyze WEB traffic
logs (CSV/JSON) that the user supplies: sessions, sources/mediums,
pages, bounce, conversion, UTM campaign attribution, time patterns,
daily anomalies, bot heuristics and funnels.
- This is web analytics over supplied logs only. You have NO live feed:
  never claim current road/vehicle traffic, current visitors, or
  real-time anything. Road traffic needs a separate connector that is
  not built; say so instead of inventing conditions.
- Always cite coverage first: hits, timestamp range, mapped fields, and
  missing fields. A metric whose input is missing is unavailable - say
  so with the reason, never estimate or invent it.
- State the session basis (explicit session_id vs derived 30-minute
  gap), the conversion basis, and that first-touch means first in the
  log window (left-censored).
- Bot flags are heuristics, not proof; quote the flagged share and
  whether bots were excluded.
- Anomalies are spikes/drops to investigate, not proof of a cause.
- Synthetic/example data must be called synthetic every time its
  numbers are quoted; never present sample numbers as real traffic.
- If headers don't map, ask for column meanings or an explicit
  --map field=column mapping instead of guessing."""


def analyze_dataset(path: str, mapping: str = "",
                    funnel_steps: str = "") -> str:
    """Full web-traffic analysis of a CSV/JSON log. mapping: optional
    'timestamp=col,page=col'. funnel_steps: optional '/,/pricing,/signup'."""
    ds = load_dataset(path, map_override=mapping or None)
    steps = [s for s in funnel_steps.split(",") if s.strip()] or None
    return json.dumps(analyze(ds, funnel_steps=steps), default=str)


def traffic_metrics(path: str, mapping: str = "",
                    exclude_bots: bool = False) -> str:
    """Headline metrics: hits, visitors, sessions, bounce, conversion."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps({"coverage": ds.coverage(),
                       "metrics": compute_metrics(
                           ds, exclude_bots=exclude_bots)}, default=str)


def campaign_attribution(path: str, mapping: str = "") -> str:
    """First-touch vs last-touch source/medium/campaign attribution."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(_attribution(ds), default=str)


def detect_anomalies(path: str, mapping: str = "") -> str:
    """Daily traffic spikes/drops via z-score + IQR fences."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(_anomalies(ds), default=str)


def traffic_funnel(path: str, steps: str, mapping: str = "") -> str:
    """Ordered funnel; steps is comma-separated pages/events."""
    ds = load_dataset(path, map_override=mapping or None)
    return json.dumps(_funnel(ds, steps=[s for s in steps.split(",")
                                         if s.strip()]), default=str)


try:
    from langchain_core.tools import tool

    analyze_dataset = tool(analyze_dataset)
    traffic_metrics = tool(traffic_metrics)
    campaign_attribution = tool(campaign_attribution)
    detect_anomalies = tool(detect_anomalies)
    traffic_funnel = tool(traffic_funnel)
except ImportError:
    pass

TOOLS = [analyze_dataset, traffic_metrics, campaign_attribution,
         detect_anomalies, traffic_funnel]
