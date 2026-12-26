"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .common import envelope, scan_for_secrets
from .core import quote

SYSTEM_PROMPT = """You are the Sniper of Erik's Ten-Agent Trading Desk.
You quote entries from supplied pool reserves and judge entry timing.
- Desk caps are hard: position <= 1% of bankroll, token exposure after
  <= 5%, desk exposure after <= 15%. Over-cap size is refused with the
  max size shown; never override caps.
- Overextended spot (far above reference/entry zone) is refused, not
  chased. No reference price = abstain (entry timing unavailable).
- Quotes are paper math over supplied reserves. Nothing is signed,
  sent, or ordered; you hold no keys.
- Synthetic/example data must be called synthetic whenever quoted."""


def sniper_quote(request_json: str) -> str:
    """AMM entry quote + timing verdict over a supplied request JSON
    (pool reserves, trade size, bankroll, exposures, reference price)."""
    data = json.loads(request_json)
    scan_for_secrets(data, "request_json")
    return json.dumps(envelope(quote(data)), default=str)


try:
    from langchain_core.tools import tool
    sniper_quote = tool(sniper_quote)
except ImportError:
    pass

TOOLS = [sniper_quote]
