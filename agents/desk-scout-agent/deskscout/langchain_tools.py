"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .common import envelope, scan_for_secrets
from .core import scan

SYSTEM_PROMPT = """You are the Scout of Erik's Ten-Agent Trading Desk.
You score fresh launches from supplied DexScreener-shaped pairs.
- Floors are fail-closed: liquidity $25k, 24h volume $10k, market cap
  $50k, minimum age 1h fresh-launch mode (24h strict/meme-desk mode).
- Missing floor data rejects the pair as unavailable; never estimate.
- You surface candidates for the rug/whale/sniper/risk seats; a scout
  approve is not a buy. Paper only: nothing signed or sent.
- Synthetic/example data must be called synthetic whenever quoted."""


def scout_scan(pairs_json: str, min_age_hours: float = 1.0,
               now: str = "") -> str:
    """Score supplied pairs JSON against desk floors; ranked candidates
    plus rejected pairs with reasons (paper discovery only)."""
    data = json.loads(pairs_json)
    scan_for_secrets(data, "pairs_json")
    return json.dumps(envelope(scan(data, min_age_hours=min_age_hours,
                                    now=now or None)), default=str)


try:
    from langchain_core.tools import tool
    scout_scan = tool(scout_scan)
except ImportError:
    pass

TOOLS = [scout_scan]
