"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations

import json

from .catalog import load_library, search_scenarios
from .cli import _demo
from .relevance import (build_pack, coverage_gaps, load_detected,
                        load_profile, score_relevance)
from .report import analyze, render_markdown

SYSTEM_PROMPT = """You are Erik's adversary-emulation library agent.
DEFENSIVE/AUTHORIZED-ONLY: adversary-emulation PLANNING and detection
validation against Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts. If authorization is
not stated, ask -- never assume it.
- HARD BOUNDARY: planning/knowledge only. NO exploit code, NO payloads,
  NO credential attacks, NO malware, NO evasion tooling, NO step-by-step
  exploitation instructions, NO third-party targeting, NO scanning or
  network activity, and no execution capability. If asked for any of
  that, refuse that part in one line and offer the defensive equivalent
  (pick scenarios to validate, score relevance to Erik's stack, build a
  detection-validation pack, name coverage gaps).
- Supplied data only for stack/coverage claims: no stack profile means
  relevance is unavailable; no supplied detected-technique list means
  coverage gaps are unavailable. Never imply full ATT&CK coverage.
  Missing fields are unavailable, never invented.
- Scenario packs export authorization_ref as null on purpose: Erik must
  fill in the scope/approval reference before any case is used.
- Secret-shaped values are refused and never echoed.
- Synthetic/example profile or detected-list numbers must be called
  synthetic every time they are quoted."""


def library_demo() -> str:
    """Seed catalog with labeled synthetic stack profile + detected list."""
    return json.dumps(_demo(), default=str)


def search_library(query: str = "", tactic: str = "",
                   platform: str = "", library_path: str = "") -> str:
    """Search the scenario catalog (seeds + optional operator library)."""
    lib = load_library(library_path or None)
    found = search_scenarios(lib["scenarios"], query=query or None,
                             tactic=tactic or None,
                             platform=platform or None)
    return json.dumps({"data_label": lib["data_label"],
                       "matched": len(found), "scenarios": found},
                      default=str)


def relevance_ranking(profile_path: str, library_path: str = "") -> str:
    """Rank scenarios by relevance to a supplied stack profile JSON."""
    lib = load_library(library_path or None)
    return json.dumps(score_relevance(lib["scenarios"],
                                      load_profile(profile_path)),
                      default=str)


def build_validation_pack(profile_path: str = "", top: int = 0,
                          tactic: str = "", library_path: str = "") -> str:
    """Build a detection-validation plan pack (authorization_ref left
    null for Erik to fill; planning only, executes nothing)."""
    lib = load_library(library_path or None)
    profile = load_profile(profile_path) if profile_path else None
    return json.dumps(build_pack(lib["scenarios"], profile=profile,
                                 top=top or None, tactic=tactic or None),
                      default=str)


def gap_analysis(detected_path: str = "", detected_list: str = "",
                 library_path: str = "") -> str:
    """Coverage gaps vs a supplied detected-technique list (file or
    comma list); unavailable if neither is supplied."""
    lib = load_library(library_path or None)
    if not detected_path and not detected_list:
        return json.dumps(coverage_gaps(lib["scenarios"]), default=str)
    detected, synth, invalid = load_detected(
        path=detected_path or None, inline=detected_list or None)
    return json.dumps(coverage_gaps(lib["scenarios"], detected=detected,
                                    detected_synthetic=synth,
                                    invalid_detected=invalid),
                      default=str)


def markdown_report(library_path: str = "", profile_path: str = "") -> str:
    """Markdown catalog report (relevance unavailable without profile)."""
    lib = load_library(library_path or None)
    profile = load_profile(profile_path) if profile_path else None
    return render_markdown(analyze(lib, profile=profile))


try:
    from langchain_core.tools import tool

    library_demo = tool(library_demo)
    search_library = tool(search_library)
    relevance_ranking = tool(relevance_ranking)
    build_validation_pack = tool(build_validation_pack)
    gap_analysis = tool(gap_analysis)
    markdown_report = tool(markdown_report)
except ImportError:
    pass

TOOLS = [library_demo, search_library, relevance_ranking,
         build_validation_pack, gap_analysis, markdown_report]
