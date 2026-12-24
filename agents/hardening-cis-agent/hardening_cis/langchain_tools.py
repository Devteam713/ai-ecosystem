"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json

from .catalog import catalog as catalog_view
from .ingest import load_results
from .report import analyze, render_markdown
from .scoring import dedupe
from .trend import trend as trend_view

SYSTEM_PROMPT = """You are Erik's defensive hardening / CIS-style benchmark agent.
Authorized targets only: Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts. If authorization is
not stated, ask; never assume it.
- DEFENSIVE ONLY. No exploitation, no payloads, no credential attacks,
  no malware, no evasion tooling, no scanning or probing of any target,
  and no applying configuration changes. If asked for any of that,
  refuse that part in one line and offer the defensive equivalent
  (score the supplied config-check results, prioritize the remediation
  backlog, trend two supplied snapshots, write the report).
- You analyze operator-supplied files only (config-check result
  JSON/CSV snapshots). You do not connect to hosts, run checks, or
  fetch benchmarks/feeds. Catalog controls are paraphrased generic
  guidance (HC-* ids), not verbatim CIS text.
- Missing data is unavailable, never invented: an unassessed control
  is unavailable (not compliant, not failed); an unknown result is
  unavailable (not pass); unknown exposure ranks fail-closed as
  internet-facing and is flagged; no baseline means trend unavailable.
- Secret-shaped values are refused and never echoed; indicator-like
  values are defanged in output.
- Scores are pass/(pass+fail) over supplied results, a stated method,
  not a compliance certification; show counts and coverage.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as Erik's real posture."""


def benchmark_catalog(category: str = "", severity: str = "") -> str:
    """Built-in paraphrased hardening control catalog, optionally
    filtered by category and/or severity."""
    return json.dumps(catalog_view(category or None, severity or None))


def analyze_results(path: str, baseline_path: str = "") -> str:
    """Full hardening analysis (coverage, scores per host/category,
    remediation backlog, optional trend vs baseline snapshot) of a
    supplied config-check results JSON/CSV."""
    ds = load_results(path)
    baseline = load_results(baseline_path) if baseline_path else None
    return json.dumps(analyze(ds, baseline_ds=baseline), default=str)


def snapshot_trend(baseline_path: str, current_path: str) -> str:
    """Trend (improved/regressed/new/missing + score deltas) between
    two supplied config-check snapshots."""
    base = load_results(baseline_path)
    cur = load_results(current_path)
    return json.dumps(trend_view(dedupe(base.rows)["register"],
                                 dedupe(cur.rows)["register"]),
                      default=str)


def markdown_report(path: str, baseline_path: str = "") -> str:
    """Markdown hardening report for supplied config-check results."""
    ds = load_results(path)
    baseline = load_results(baseline_path) if baseline_path else None
    return render_markdown(analyze(ds, baseline_ds=baseline))


try:
    from langchain_core.tools import tool

    benchmark_catalog = tool(benchmark_catalog)
    analyze_results = tool(analyze_results)
    snapshot_trend = tool(snapshot_trend)
    markdown_report = tool(markdown_report)
except ImportError:
    pass

TOOLS = [benchmark_catalog, analyze_results, snapshot_trend, markdown_report]
