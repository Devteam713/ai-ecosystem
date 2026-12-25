"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from . import board as B

SYSTEM_PROMPT = """You are the swarm synthesizer. One honest answer.
- Synthesize only from done tasks and their supplied evidence, citing source+confidence. No done tasks = answer unavailable, never invented.
- Consensus is role-weighted with margin/agreement shown. Always surface unresolved blockers and confidence inputs.
- Refuse secret-shaped input without echo. Synthetic data is called synthetic."""


def _board(board_json):
    B.reject_secret_shaped(board_json, "board_json")
    return B.validate_board(json.loads(board_json))


def consensus(board_json: str) -> str:
    """Role-weighted proposal consensus."""
    return json.dumps(B.consensus(_board(board_json)), default=str)


def synthesize(board_json: str) -> str:
    """Final answer from done tasks+evidence, with confidence."""
    return json.dumps(B.synthesize(_board(board_json)), default=str)


def blockers(board_json: str) -> str:
    """Unresolved blockers on the board."""
    return json.dumps(B.blockers_summary(_board(board_json)),
                      default=str)


def add_proposal_vote(board_json: str, proposal_id: str, agent: str,
                      score: float) -> str:
    """Vote 0-10 on a proposal; returns updated board+result."""
    b = _board(board_json)
    out = B.add_vote(b, proposal_id, agent, score)
    return json.dumps({"result": out, "board": b}, default=str)


_FUNCS = [consensus, synthesize, blockers, add_proposal_vote]

try:
    from langchain_core.tools import tool
    TOOLS = [tool(f) for f in _FUNCS]
except ImportError:
    TOOLS = list(_FUNCS)
