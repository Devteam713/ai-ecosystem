"""LangChain tools over the context store (plain functions if langchain_core
absent, same pattern as project-memory-agent / Firefly / Rekit Advisor)."""
from __future__ import annotations

import json
import os

from .ranking import context_pack as _context_pack
from .signals import Store, snapshot
from .suggest import suggestions as _suggestions

STORE_PATH = os.environ.get("CTXAGENT_STORE", "context/signals.json")

SYSTEM_PROMPT = """You are the context-aware agent. You act on situational signals
(time, calendar, location, active project, notes, messages, device) that Erik
supplied locally; each source is opt-in and each signal carries an age and TTL.
- Start from context_snapshot; cite signal freshness (age/TTL) when you use one.
- Never treat a stale signal as current. Say it is stale and ask for a refresh.
- If signals conflict (two locations, overlapping events), surface the conflict;
  do not silently pick one.
- For a task, pull context_pack under a token budget; report gaps instead of
  guessing past them, and note any stale signals inside the pack.
- Suggestions are deterministic rules citing a signal; present the citation,
  do not invent urgency the rules did not fire.
- Context is local-only and secret shapes are redacted; never ask Erik to paste
  a secret, password, card or SSN into a signal, note or message.
- No live calendar/device feed is connected unless Erik connects one; file/JSON
  ingest is the only input. Never claim live data you do not have."""


def _store() -> Store:
    return Store.load(STORE_PATH)


def context_snapshot() -> str:
    """Current situational snapshot: signals with age/TTL/stale flags + conflicts."""
    return json.dumps(snapshot(_store()), default=str)


def context_pack(query: str, token_budget: int = 800) -> str:
    """Ranked context pack for a query/task under a token budget, vs baseline."""
    return json.dumps(_context_pack(_store(), query, token_budget=token_budget),
                      default=str)


def suggestions() -> str:
    """Deterministic proactive suggestions, each citing signal + rule."""
    return json.dumps(_suggestions(_store()), default=str)



try:
    from langchain_core.tools import tool

    context_snapshot = tool(context_snapshot)
    context_pack = tool(context_pack)
    suggestions = tool(suggestions)
except ImportError:
    pass

TOOLS = [context_snapshot, context_pack, suggestions]
