"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, same pattern as business-analytics-agent)."""
from __future__ import annotations

import json

from .core import load_store, rank_roadmap, release_notes
from .report import build_report

SYSTEM_PROMPT = """You are the product manager agent. You work from a JSON
product store the user supplies (roadmap, stories, metrics, experiments).
- RICE = reach * impact * confidence / effort; confidence is 0..1 and effort
  is person-weeks. An item missing any RICE input is unscored - say which
  input is missing, never estimate it silently.
- Metrics progress is current/target only when both are recorded; a missing
  current or target is unavailable, not zero. State whether higher or lower
  is better only if the user said so.
- Experiment lift needs a recorded baseline and result; without them the
  result is unavailable. A decision (ship/kill/iterate) is the user's call -
  report the recorded decision, do not invent one.
- Release notes come only from shipped roadmap items and done stories.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as the user's real product data.
- You do not connect to Jira/Linear/GitHub or any tracker unless a separate
  approved connector exists; ask for an export or store file instead."""


def product_report(store_path: str) -> str:
    """Full product report (roadmap, RICE, backlog, metrics, experiments)."""
    return json.dumps(build_report(load_store(store_path)), default=str)


def rice_ranking(store_path: str) -> str:
    """RICE ranking of roadmap items; unscored items list missing inputs."""
    return json.dumps(rank_roadmap(load_store(store_path)), default=str)


def make_release_notes(store_path: str, version: str = "") -> str:
    """Release notes (Markdown + groups) from shipped items/done stories."""
    return json.dumps(release_notes(load_store(store_path),
                                    version=version or None), default=str)


def metrics_and_experiments(store_path: str) -> str:
    """Metrics tree progress and experiment lift/decision view."""
    r = build_report(load_store(store_path))
    return json.dumps({"metrics": r["metrics"],
                       "experiments": r["experiments"]}, default=str)


try:
    from langchain_core.tools import tool

    product_report = tool(product_report)
    rice_ranking = tool(rice_ranking)
    make_release_notes = tool(make_release_notes)
    metrics_and_experiments = tool(metrics_and_experiments)
except ImportError:
    pass

TOOLS = [product_report, rice_ranking, make_release_notes, metrics_and_experiments]
