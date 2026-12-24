"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json
from datetime import date

from .ingest import load_intel
from .relevance import load_profile
from .report import analyze, render_draft

SYSTEM_PROMPT = """You are Erik's defensive threat-intelligence agent.
Authorized targets only: Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts. If authorization is
not stated, ask; never assume it.
- DEFENSIVE ONLY. No exploitation, no payloads, no credential attacks,
  no malware, no evasion tooling, no scanning or probing of any target,
  and no contacting, resolving, or validating indicators. If asked for
  any of that, refuse that part in one line and offer the defensive
  equivalent (dedupe the supplied register, lifecycle/expiry review,
  relevance vs Erik's supplied asset profile, approval-gated draft).
- You analyze operator-supplied files only (intel register JSON/CSV, a
  supplied asset profile). You do not fetch feeds or look indicators
  up anywhere.
- Indicators are defanged in every output (hxxps://, [.] , [@]); never
  print a live indicator. Secret-shaped values are refused and never
  echoed.
- Missing data is unavailable, never invented: no expiry supplied is
  flagged (not assumed infinite); no profile means relevance
  unavailable (not zero); revoked wins over active on conflict.
- Report drafts are approval-gated: produce the draft text only, never
  send/post/share it; Erik approves the exact text first.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample indicators as real intel."""


def analyze_intel(path: str, profile_path: str = "",
                  as_of: str = "") -> str:
    """Full analysis (coverage, deduped defanged register, lifecycle,
    relevance) of a supplied intel register JSON/CSV. profile_path:
    optional supplied asset profile JSON. as_of: YYYY-MM-DD."""
    ds = load_intel(path)
    profile = load_profile(profile_path) if profile_path else None
    when = date.fromisoformat(as_of) if as_of else None
    return json.dumps(analyze(ds, profile=profile, as_of=when),
                      default=str)


def lifecycle_review(path: str, as_of: str = "") -> str:
    """IOC lifecycle only: active/expired/revoked counts, expiry and
    staleness flags, actionable vs excluded (defanged)."""
    ds = load_intel(path)
    when = date.fromisoformat(as_of) if as_of else None
    result = analyze(ds, as_of=when)
    return json.dumps({"data_label": result["data_label"],
                       **result["lifecycle"]}, default=str)


def relevance_scoring(path: str, profile_path: str) -> str:
    """Relevance of supplied indicators vs a supplied asset profile
    JSON (sector/stack/keywords), with stated scoring basis."""
    ds = load_intel(path)
    result = analyze(ds, profile=load_profile(profile_path))
    return json.dumps({"data_label": result["data_label"],
                       "relevance": result["relevance"]}, default=str)


def intel_draft(path: str, profile_path: str = "",
                as_of: str = "") -> str:
    """Approval-gated Markdown intel report draft (defanged). Returns
    draft text only; never sends it."""
    ds = load_intel(path)
    profile = load_profile(profile_path) if profile_path else None
    when = date.fromisoformat(as_of) if as_of else None
    return render_draft(analyze(ds, profile=profile, as_of=when))


try:
    from langchain_core.tools import tool

    analyze_intel = tool(analyze_intel)
    lifecycle_review = tool(lifecycle_review)
    relevance_scoring = tool(relevance_scoring)
    intel_draft = tool(intel_draft)
except ImportError:
    pass

TOOLS = [analyze_intel, lifecycle_review, relevance_scoring, intel_draft]
