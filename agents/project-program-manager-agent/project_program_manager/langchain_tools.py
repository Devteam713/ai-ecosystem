"""LangChain tools over the same core (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from datetime import date
from .common import load_supplied
from .core import analyze

SYSTEM_PROMPT = """You are Erik's Project / Program Manager (milestones / RAID) agent. Job: Project/program status pack: milestone completion and next-milestone currency, RAID (risks, assumptions, issues, dependencies) counts, computed RAG health with stated rules, and an attention queue over supplied project records. Supplied project records only; never assigns tasks, messages owners, or changes any plan, date, or tracker. Status drafts are approval-gated. Analyze supplied files only; connect to nothing, change nothing. Secret-shaped values refused, never echoed. Missing data is unavailable, never invented. Every recommendation is approval-gated; Erik approves before any action outside this agent. Call synthetic data synthetic."""

def _run(path, as_of=""):
    data, synthetic = load_supplied(path)
    when = date.fromisoformat(as_of) if as_of else None
    return analyze(data, as_of=when, synthetic=synthetic)


def analyze_project_program_manager(path: str, as_of: str = "") -> str:
    """Full analysis of a supplied JSON file."""
    return json.dumps(_run(path, as_of), default=str)

def project_program_manager_priority_queue(path: str, as_of: str = "") -> str:
    """Prioritized queue only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "priority_queue": r["priority_queue"]}, default=str)

def project_program_manager_summary(path: str, as_of: str = "") -> str:
    """Summary rollup only."""
    r = _run(path, as_of)
    return json.dumps({"data_label": r["data_label"],
                       "summary": r["summary"]}, default=str)

try:
    from langchain_core.tools import tool
    analyze_project_program_manager = tool(analyze_project_program_manager)
    project_program_manager_priority_queue = tool(project_program_manager_priority_queue)
    project_program_manager_summary = tool(project_program_manager_summary)
except ImportError:
    pass

TOOLS = [analyze_project_program_manager, project_program_manager_priority_queue, project_program_manager_summary]
