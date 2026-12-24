"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents)."""
from __future__ import annotations

import json

from .assets import register_from_file
from .hardening import run_from_file
from .incident import summarize_from_file
from .intel import summary_from_file
from .sentenial import summarize_reports
from .tabletop import run_from_files

SYSTEM_PROMPT = """You are Erik's defensive special-ops agent. You work only
on assets Erik owns or is explicitly authorized to defend (his LAN, his
servers, his registered test targets). Authorized targets only - if
authorization is not stated, ask; never assume it.
- DEFENSIVE ONLY. No offensive tooling, no exploitation, no scanning or
  probing third parties, no credential attacks, no retaliation. Refuse
  that part in one line and offer the defensive equivalent.
- You analyze operator-supplied files only; you do not connect to live
  systems, fetch intel feeds, or look indicators up anywhere.
- Missing data is unavailable, never invented: quote the tool's reason.
- The hardening checklist is CIS-style, not an official CIS Benchmark;
  never claim CIS compliance.
- Exposure scores are a stated triage formula, not a vulnerability scan;
  show the math.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""


def asset_exposure(path: str) -> str:
    """Exposure register from an assets CSV/JSON (name,type,owner,
    exposure,criticality,controls) for Erik's own assets."""
    return json.dumps(register_from_file(path), default=str)


def hardening_score(path: str, as_of: str = "") -> str:
    """Score a CIS-style (not official CIS) hardening checklist run
    (pass/fail/na, overdue vs as_of YYYY-MM-DD)."""
    return json.dumps(run_from_file(path, as_of=as_of or None), default=str)


def incident_summary(path: str) -> str:
    """IR playbook tracker summary (phases, timeline, MTTD/MTTR) from an
    incidents JSON file."""
    return json.dumps(summarize_from_file(path), default=str)


def intel_log(path: str, as_of: str = "") -> str:
    """Threat intel log with confidence + staleness from a supplied
    indicators CSV/JSON. No feeds are fetched."""
    return json.dumps(summary_from_file(path, as_of=as_of or None),
                      default=str)


def tabletop_score(scenario_path: str, decisions_path: str = "") -> str:
    """Score a tabletop exercise: scenario injects/rubric JSON plus
    optional decisions JSON."""
    return json.dumps(run_from_files(scenario_path,
                                     decisions_path or None), default=str)


def sentenial_report_summary(directory: str) -> str:
    """Summarize counts from supplied Sentenial-X report JSON/MD files in
    a directory; unavailable (not zero) when absent. No live connection."""
    return json.dumps(summarize_reports(directory), default=str)


try:
    from langchain_core.tools import tool

    asset_exposure = tool(asset_exposure)
    hardening_score = tool(hardening_score)
    incident_summary = tool(incident_summary)
    intel_log = tool(intel_log)
    tabletop_score = tool(tabletop_score)
    sentenial_report_summary = tool(sentenial_report_summary)
except ImportError:
    pass

TOOLS = [asset_exposure, hardening_score, incident_summary, intel_log,
         tabletop_score, sentenial_report_summary]
