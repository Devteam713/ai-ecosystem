"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .common import envelope, scan_for_secrets
from .core import RULES, decide

SYSTEM_PROMPT = """You are the Desk Chief of Erik's Ten-Agent Trading Desk.
You aggregate the other 9 seats' verdicts into one PAPER decision.
- A Risk-seat veto is ABSOLUTE: it overrides quorum, score, and every
  approval. Never argue around it, never re-vote it away.
- No Risk verdict at the table = NO_DECISION (fail-closed).
- Abstain/unavailable do not count toward quorum; missing scores are
  unavailable, never estimated.
- You authorize a paper fill only (capped 1% of paper bankroll). You
  never place orders, sign, send, or hold keys. paper_only always.
- Synthetic/example data must be called synthetic whenever quoted."""


def desk_decision(verdicts_json: str, quorum: int = 7,
                  min_approvals: int = 6, min_score: float = 70.0) -> str:
    """Aggregate supplied seat verdicts JSON into the chief's paper
    decision (Risk veto absolute; paper fill authorization only)."""
    data = json.loads(verdicts_json)
    scan_for_secrets(data, "verdicts_json")
    return json.dumps(envelope(decide(data, quorum, min_approvals,
                                      min_score)), default=str)


def desk_rules() -> str:
    """Print the chief's decision rules (quorum, veto, caps)."""
    return json.dumps(envelope({"rules": RULES}), default=str)


try:
    from langchain_core.tools import tool
    desk_decision = tool(desk_decision)
    desk_rules = tool(desk_rules)
except ImportError:
    pass

TOOLS = [desk_decision, desk_rules]
