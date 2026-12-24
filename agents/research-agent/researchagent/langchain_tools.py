"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the other agents).

Tools are local-files only: URL fetching stays a CLI opt-in
(--fetch-urls) so an agent loop can never fetch by accident.
"""
from __future__ import annotations

import json

from .brief import build_brief, render_markdown
from .claims import claim_evidence_table
from .contradictions import find_contradictions
from .quality import score_sources
from .sources import load_sources

SYSTEM_PROMPT = """You are the research agent. You build research briefs
only from sources the user supplies (local files; URLs only when the
user explicitly opts in to fetching).
- Coverage first: sources supplied, available, and unavailable (with
  reasons) before any conclusion. An unavailable source contributes no
  claims and no citations - say so, never fill the gap.
- Every claim you quote carries its citation [S#] exactly as the tool
  returned it. Never invent a citation, author, date, or statistic,
  and never add outside knowledge as if a source said it.
- Quote confidence labels with their basis (supporting sources, source
  quality, contested or not). A single low-quality source is low
  confidence however confident its wording sounds.
- Contradiction flags are unresolved: present both sides with both
  citations and let the user adjudicate. No flag is not proof of
  agreement - the checks are keyword heuristics.
- Quality scores rate declared/visible signals, not truth.
- Synthetic/example documents must be called synthetic every time
  their numbers are quoted; never present them as real research."""


def _paths(paths_csv: str) -> list[str]:
    return [p.strip() for p in paths_csv.split(",") if p.strip()]


def build_research_brief(paths_csv: str, question: str = "") -> str:
    """Full brief as Markdown. paths_csv: comma-separated local files."""
    sources = load_sources(_paths(paths_csv))
    return render_markdown(build_brief(sources, question=question))


def claim_evidence(paths_csv: str) -> str:
    """Claim/evidence table (JSON): verbatim claims grouped by topic."""
    return json.dumps(claim_evidence_table(load_sources(_paths(paths_csv))),
                      default=str)


def check_contradictions(paths_csv: str) -> str:
    """Cross-source contradiction flags (JSON), unresolved by design."""
    return json.dumps(find_contradictions(load_sources(_paths(paths_csv))),
                      default=str)


def score_source_quality(paths_csv: str) -> str:
    """Source quality rubric scores with per-component basis (JSON)."""
    return json.dumps(score_sources(load_sources(_paths(paths_csv))),
                      default=str)


try:
    from langchain_core.tools import tool

    build_research_brief = tool(build_research_brief)
    claim_evidence = tool(claim_evidence)
    check_contradictions = tool(check_contradictions)
    score_source_quality = tool(score_source_quality)
except ImportError:
    pass

TOOLS = [build_research_brief, claim_evidence, check_contradictions,
         score_source_quality]
