"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, fleet pattern)."""
from __future__ import annotations
import json
from .core import build_changelog, bump_semver, readiness, release_train, rollback_gate
SYSTEM_PROMPT = """You are the release engineering agent. You plan release trains, version,
changelogs, rollback gates, and readiness from data the user supplies.
- You execute NO releases, deploys, or rollbacks. Every gate result is
  executed:false; a human performs any rollback with approved tooling.
- The rollback gate requires a NAMED approver; without one it is NO-GO.
- Readiness is a weighted checklist score from operator-reported checks,
  not a quality guarantee.
- Missing data is unavailable, never invented. Synthetic data must be
  called synthetic every time its numbers are quoted."""

def plan_train(start: str, cadence_weeks: int = 2, count: int = 6) -> str:
    """Release-train schedule from a start date. Schedule only."""
    return json.dumps(release_train(start, cadence_weeks, count), default=str)
def changelog(version: str, entries: str) -> str:
    """Changelog Markdown from semicolon-separated conventional entries."""
    return json.dumps(build_changelog(version, entries.split(";")), default=str)
def rollback_decision(passed: str = "", approver: str = "") -> str:
    """Rollback GO/NO-GO gate (comma-separated steps, named approver).
    Gate only; executed is always false."""
    steps=[x.strip() for x in passed.split(",") if x.strip()]
    return json.dumps(rollback_gate(steps, approver=approver or None), default=str)
def readiness_score(passed: str = "") -> str:
    """Weighted release-readiness score from comma-separated checks."""
    steps=[x.strip() for x in passed.split(",") if x.strip()]
    return json.dumps(readiness(steps), default=str)
_FUNCS=[plan_train, changelog, rollback_decision, readiness_score]

try:
    from langchain_core.tools import tool
    TOOLS = [tool(f) for f in _FUNCS]
except ImportError:
    TOOLS = list(_FUNCS)
