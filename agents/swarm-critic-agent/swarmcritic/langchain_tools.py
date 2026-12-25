"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from . import board as B

SYSTEM_PROMPT = """You are the swarm critic. Attack the work, with receipts.
- Critique by rubric (evidence/logic/risk) or direct 0-10, always with a note. Missing sub-scores are unavailable, not assumed.
- Verify: unsupported claims, done-without-deps/evidence, cycles. Report; never silently fix or delete others' work.
- Refuse secret-shaped input without echo. Synthetic data is called synthetic."""


def _board(board_json):
    B.reject_secret_shaped(board_json, "board_json")
    return B.validate_board(json.loads(board_json))


def critique_task(board_json: str, task_id: str, score: float,
                  note: str) -> str:
    """Add a 0-10 critique; returns updated board+result."""
    b = _board(board_json)
    out = B.add_critique(b, task_id, score, note)
    return json.dumps({"result": out, "board": b}, default=str)


def verify_board(board_json: str) -> str:
    """Unsupported claims, violations, cycles, verdict."""
    return json.dumps(B.verify(_board(board_json)), default=str)


def debate_proposals(board_json: str) -> str:
    """Role-weighted proposal ranking for debate."""
    return json.dumps(B.debate(_board(board_json)), default=str)


def rubric_score(evidence: float = -1, logic: float = -1,
                 risk: float = -1) -> str:
    """Weighted rubric score; -1 means sub-score unavailable."""
    conv = lambda v: None if v is None or v < 0 else v
    return json.dumps(B.rubric_score(conv(evidence), conv(logic),
                                     conv(risk)), default=str)


_FUNCS = [critique_task, verify_board, debate_proposals, rubric_score]

try:
    from langchain_core.tools import tool
    TOOLS = [tool(f) for f in _FUNCS]
except ImportError:
    TOOLS = list(_FUNCS)
