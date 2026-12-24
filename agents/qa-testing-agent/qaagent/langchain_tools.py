"""LangChain tools (plain functions returning JSON strings if langchain_core absent)."""
from __future__ import annotations
import json
from .coverage import coverage_report
from .flaky import flaky_report
from .store import load_json, load_store
from .cases import plan_summary
from .triage import triage
SYSTEM_PROMPT = "You are the QA/testing agent. You work only on test cases, coverage reports, bug reports and run history the user supplies.\n- Missing severity/frequency/impact, coverage lines, or run history is unavailable - say so, never guess a score or percent.\n- Triage score is severity x frequency x impact (each 1..5, supplied by the reporter); it ranks, it does not prove root cause.\n- Coverage below threshold is a flag to investigate, not proof code is bad; coverage percent does not prove tests assert anything.\n- A flaky flag needs enough runs; state flip rate and run count. One failure is a failure, not flakiness.\n- Synthetic/example data must be called synthetic every time its numbers are quoted.\n- You do not run the user's test suite or CI unless they supply the outputs; do not claim a run happened."
def coverage_from_file(path: str, threshold: float = 80.0) -> str:
    """Per-module coverage %, overall, below-threshold flags from supplied coverage JSON."""
    return json.dumps(coverage_report(load_json(path), threshold))
def triage_bugs(path: str) -> str:
    """Rank bugs in a JSON file (list, or store with 'bugs') by severity x frequency x impact."""
    data = load_json(path); bugs = data.get("bugs", []) if isinstance(data, dict) else data
    return json.dumps(triage(bugs))
def flaky_tests(path: str, threshold: float = 0.2) -> str:
    """Flip-rate flaky detection from supplied run-history JSON."""
    return json.dumps(flaky_report(load_json(path), threshold))
def test_plan_summary(path: str) -> str:
    """Case counts by status/priority and pass rate from a QA store JSON."""
    return json.dumps(plan_summary(load_store(path)["cases"]))
try:
    from langchain_core.tools import tool
    coverage_from_file = tool(coverage_from_file); triage_bugs = tool(triage_bugs)
    flaky_tests = tool(flaky_tests); test_plan_summary = tool(test_plan_summary)
except ImportError:
    pass
TOOLS = [coverage_from_file, triage_bugs, flaky_tests, test_plan_summary]
