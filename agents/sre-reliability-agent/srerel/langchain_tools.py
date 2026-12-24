"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_json
from .slo import slo_report as _slo
from .toil import toil_analysis as _toil
from .backlog import prioritize_backlog as _backlog

SYSTEM_PROMPT = """You are the SRE reliability agent. You work only on JSON
metrics the user supplies: SLO targets/observed counts, toil logs, and
reliability backlog scores.
- No infra changes, restarts, or rollbacks without explicit authorization,
  and you never perform them yourself; you compute and rank, humans act.
- No invented telemetry: observed availability, event counts, and toil
  hours are exactly what was supplied. Missing data is unavailable, never
  estimated. Burn rate and priority scores are labeled arithmetic/heuristics.
- Any recommendation that would change infrastructure, freeze releases, or
  page people is a draft for human approval, never executed by you.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""


def slo_report(path: str) -> str:
    """SLO/error-budget (remaining, burn rate) from supplied metrics JSON."""
    return json.dumps(_slo(load_json(path)), default=str)

def toil_analysis(path: str) -> str:
    """Toil-log analysis (hours/week, automatable share) from supplied JSON."""
    return json.dumps(_toil(load_json(path)), default=str)

def prioritize_backlog(path: str) -> str:
    """Reliability backlog impact/effort ranking from supplied JSON."""
    return json.dumps(_backlog(load_json(path)), default=str)

try:
    from langchain_core.tools import tool

    slo_report = tool(slo_report)
    toil_analysis = tool(toil_analysis)
    prioritize_backlog = tool(prioritize_backlog)
except ImportError:
    pass

TOOLS = [slo_report, toil_analysis, prioritize_backlog]
