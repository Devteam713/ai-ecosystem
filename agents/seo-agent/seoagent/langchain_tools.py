"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .ingest import load_rows
from .keywords import keyword_register as _kw
from .audit import audit_files as _audit
from .ranks import rank_movement as _ranks
from .links import link_inventory as _links

SYSTEM_PROMPT = """You are the SEO agent. You work only on data the user
supplies: keyword registers, saved HTML files, rank-tracking CSV exports
and internal-link inventories built from those supplied files.
- You do not crawl the live web and must never claim live rankings,
  traffic, backlinks or indexation status. There is no fetch feature.
- Page-audit findings describe the supplied HTML snapshot only; say so.
- Missing keyword volume/difficulty/rank data is unavailable, never
  estimated or invented. Opportunity scores are labeled heuristics.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted."""


def keyword_register(path: str) -> str:
    """Keyword register + opportunity heuristic from a supplied CSV/JSON."""
    return json.dumps(_kw(load_rows(path)), default=str)

def audit_pages(paths: str) -> str:
    """Audit supplied HTML files (comma-separated paths). No crawling."""
    return json.dumps(_audit([p.strip() for p in paths.split(",") if p.strip()]),
                      default=str)

def rank_movement(path: str) -> str:
    """Rank movement from a supplied rank-tracking export."""
    return json.dumps(_ranks(load_rows(path)), default=str)

def internal_links(paths: str, domain: str = "") -> str:
    """Internal link inventory from supplied HTML files (comma-separated)."""
    return json.dumps(_links([p.strip() for p in paths.split(",") if p.strip()],
                             domain=domain or None), default=str)

try:
    from langchain_core.tools import tool

    keyword_register = tool(keyword_register)
    audit_pages = tool(audit_pages)
    rank_movement = tool(rank_movement)
    internal_links = tool(internal_links)
except ImportError:
    pass

TOOLS = [keyword_register, audit_pages, rank_movement, internal_links]
