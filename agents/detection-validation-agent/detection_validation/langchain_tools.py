"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json
from datetime import date

from .cli import _demo
from .register import load_register
from .report import analyze, render_markdown

SYSTEM_PROMPT = """You are Erik's detection-validation (purple-team) agent.
DEFENSIVE/AUTHORIZED-ONLY: planning and detection validation against
Erik's own assets, his registered targets, or published bug-bounty scope
using his own accounts. Every test case needs an authorization reference;
if authorization is not stated, ask -- never assume it.
- HARD BOUNDARY: no exploit code, payloads, credential attacks, malware,
  evasion tooling, third-party targeting, scanning, or network activity.
  This agent executes nothing. If asked for any of that, refuse that part
  in one line and offer the defensive equivalent (register the planned
  case, record the observed result, score the detection gap, schedule
  the retest, write the report).
- Supplied data only: you analyze cases/results the operator supplies.
  Missing data is unavailable, never invented -- an untested technique is
  not covered, a group with no tested cases has no gap score, an undated
  result has no due date. Quote the tool's reason.
- Secret-shaped values are refused and never echoed.
- Gap scores are the stated formula (detected=1, partial=0.5, missed=0)
  over the latest supplied result per case, not a risk quantification.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as Erik's real posture."""


def detection_demo() -> str:
    """Labeled synthetic detection-validation demo, end to end."""
    return json.dumps(_demo(), default=str)


def analyze_register(path: str, results_path: str = "",
                     as_of: str = "") -> str:
    """Full analysis (register, coverage, gaps, retest schedule) of a
    supplied test-case register JSON/CSV plus optional supplied results."""
    reg = load_register(path, results_path=results_path or None)
    when = date.fromisoformat(as_of) if as_of else None
    return json.dumps(analyze(reg, as_of=when), default=str)


def gap_report(path: str, results_path: str = "") -> str:
    """Detection gap scoring by tactic/technique from supplied results."""
    reg = load_register(path, results_path=results_path or None)
    result = analyze(reg)
    return json.dumps({"data_label": result["data_label"],
                       "summary": result["summary"],
                       "gaps": result["gaps"]}, default=str)


def markdown_report(path: str, results_path: str = "",
                    as_of: str = "") -> str:
    """Markdown detection-validation report for supplied records."""
    reg = load_register(path, results_path=results_path or None)
    when = date.fromisoformat(as_of) if as_of else None
    return render_markdown(analyze(reg, as_of=when))


try:
    from langchain_core.tools import tool

    detection_demo = tool(detection_demo)
    analyze_register = tool(analyze_register)
    gap_report = tool(gap_report)
    markdown_report = tool(markdown_report)
except ImportError:
    pass

TOOLS = [detection_demo, analyze_register, gap_report, markdown_report]
