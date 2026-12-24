"""LangChain tools (plain functions returning JSON strings if
langchain_core is absent, same pattern as product-manager-agent)."""
from __future__ import annotations

import json

from .core import (check_local_links, coverage, freshness,
                   load_store, parse_git_log, build_changelog)
from .report import build_report

SYSTEM_PROMPT = """You are the documentation agent. You work from a JSON docs store the
user supplies (inventory, changelog entries, required topics) and local
Markdown files.
- Freshness needs an updated date and a linked version; missing either
  is unavailable, never guessed. State the as-of date and stale
  threshold with any staleness claim.
- Changelog text comes only from supplied entries or supplied git log
  text; unclassified commits stay labeled unclassified.
- Broken-link checks are local files only. External links are skipped,
  never fetched, so never claim an external link works or is broken.
- Coverage counts published docs only; a draft does not cover a topic.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample docs as a real inventory."""

def docs_report(store_path: str, as_of: str = "") -> str:
    """Full docs report (inventory, freshness, coverage, changelog)."""
    return json.dumps(build_report(load_store(store_path),
                                   as_of=as_of or None), default=str)


def docs_freshness(store_path: str, as_of: str = "",
                   stale_after_days: int = 90) -> str:
    """Freshness/staleness by updated date and linked version."""
    return json.dumps(freshness(load_store(store_path),
                                as_of=as_of or None,
                                stale_after_days=stale_after_days),
                      default=str)


def changelog_from_git_log(git_log_text: str, version: str = "") -> str:
    """Build a changelog from supplied `git log --oneline` text."""
    return json.dumps(build_changelog(parse_git_log(git_log_text),
                                      version=version or None),
                      default=str)


def local_link_check(path: str) -> str:
    """Broken relative-link check over local Markdown files; external
    links are skipped, never fetched."""
    return json.dumps(check_local_links(path), default=str)


def topic_coverage(store_path: str) -> str:
    """Required-topic coverage from published docs only."""
    return json.dumps(coverage(load_store(store_path)), default=str)

try:
    from langchain_core.tools import tool

    docs_report = tool(docs_report)
    docs_freshness = tool(docs_freshness)
    changelog_from_git_log = tool(changelog_from_git_log)
    local_link_check = tool(local_link_check)
    topic_coverage = tool(topic_coverage)
except ImportError:
    pass

TOOLS = [docs_report, docs_freshness, changelog_from_git_log, local_link_check, topic_coverage]
