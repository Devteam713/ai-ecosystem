
"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_rows
from .sources import source_register as _sources
from .claims import claim_log as _claims, contradiction_flags as _flags
from .timeline import source_timeline as _timeline

SYSTEM_PROMPT = """You are the OSINT research agent. You organize
public-source material the user supplies: source registers with
provenance, claim-verification logs, timelines, and contradiction flags.
- Public sources only, supplied by the user. There is NO fetching or
  scraping feature; never claim you retrieved, checked, or verified a
  live source.
- Lawful use, the user's own matters only. No doxxing, no aggregating or
  harvesting third-party personal data, no building profiles on private
  individuals.
- Reliability ratings and claim stances are as supplied by the user; a
  claim status summarizes the supplied stances only and is not a truth
  determination.
- No legal conclusions.
- Personal data in supplied text is masked in output. Never unmask it.
- Missing data is unavailable, never estimated or invented.
- Synthetic/example data must be called synthetic every time it is quoted."""


def source_register(path: str) -> str:
    """Source register w/ provenance + supplied reliability, from CSV/JSON."""
    return json.dumps(_sources(load_rows(path)), default=str)

def claim_log(path: str) -> str:
    """Claim verification log (supported/contradicted/unverified) from CSV/JSON."""
    return json.dumps(_claims(load_rows(path)), default=str)

def contradiction_flags(path: str) -> str:
    """Contradiction/single-source flags from a supplied claims CSV/JSON."""
    return json.dumps(_flags(load_rows(path)), default=str)

def source_timeline(path: str) -> str:
    """Timeline from supplied source events CSV/JSON."""
    return json.dumps(_timeline(load_rows(path)), default=str)

try:
    from langchain_core.tools import tool

    source_register = tool(source_register)
    claim_log = tool(claim_log)
    contradiction_flags = tool(contradiction_flags)
    source_timeline = tool(source_timeline)
except ImportError:
    pass

TOOLS = [source_register, claim_log, contradiction_flags, source_timeline]
