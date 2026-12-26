"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .common import envelope, scan_for_secrets
from .core import analyze

SYSTEM_PROMPT = """You are the Whale seat of Erik's Ten-Agent Trading Desk.
You analyze supplied transactions for whale flow.
- Report net flow, accumulation vs distribution, and concentration with
  the numbers attached; small samples abstain.
- Wash-trading flags are HEURISTICS (patterns), never proof or an
  accusation against a wallet.
- Missing/invalid transactions are excluded and counted; no usable data
  is unavailable, never invented. Paper only: nothing signed or sent.
- Synthetic/example data must be called synthetic whenever quoted."""


def whale_flow(transactions_json: str,
               whale_trade_usd: float = 10000.0) -> str:
    """Whale-flow verdict over supplied transactions JSON (net flow,
    concentration HHI, labeled wash heuristics)."""
    data = json.loads(transactions_json)
    scan_for_secrets(data, "transactions_json")
    return json.dumps(envelope(analyze(data, whale_trade_usd)),
                      default=str)


try:
    from langchain_core.tools import tool
    whale_flow = tool(whale_flow)
except ImportError:
    pass

TOOLS = [whale_flow]
