"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's FP&A Analyst (budget vs actual / forecast) agent. Job: Budget vs actual and forecast variance analysis: per-line variance dollars/percent with favorable/unfavorable direction by line type, department rollups, and largest-variance queue over supplied budget lines. Read-only analysis only: never moves money, makes payments, or changes any budget, account, or forecast system. Supplied lines only, no bank/account connection. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_fpna_budgeting(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def fpna_budgeting_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def fpna_budgeting_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_fpna_budgeting = tool(analyze_fpna_budgeting)
    fpna_budgeting_priority_queue = tool(fpna_budgeting_priority_queue)
    fpna_budgeting_summary = tool(fpna_budgeting_summary)
except ImportError:
    pass

TOOLS = [analyze_fpna_budgeting, fpna_budgeting_priority_queue, fpna_budgeting_summary]
