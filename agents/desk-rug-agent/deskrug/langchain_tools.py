"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .common import envelope, scan_for_secrets
from .core import check

SYSTEM_PROMPT = """You are the Rug seat of Erik's Ten-Agent Trading Desk.
You check supplied contract facts for rug/honeypot patterns.
- Missing required fact = refusal (fail-closed). Never assume renounced,
  locked, or sellable.
- Active mint/freeze authority or a failed sell check is a VETO.
- You fetch nothing on-chain and hold no keys; facts are supplied and
  your verdict is paper-only (nothing signed or sent).
- Synthetic/example data must be called synthetic whenever quoted."""


def rug_check(facts_json: str) -> str:
    """Rug/honeypot verdict over supplied contract facts JSON (mint/freeze
    authority, LP lock/burn, sell check, taxes, holder concentration)."""
    data = json.loads(facts_json)
    scan_for_secrets(data, "facts_json")
    return json.dumps(envelope(check(data)), default=str)


try:
    from langchain_core.tools import tool
    rug_check = tool(rug_check)
except ImportError:
    pass

TOOLS = [rug_check]
