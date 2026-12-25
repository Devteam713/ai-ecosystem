"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from . import board as B

SYSTEM_PROMPT = """You are the swarm researcher. Evidence or it did not happen.
- Record only supplied claim+source+confidence; dedupe repeats. Never invent claims or sources, never fetch the network.
- Score by source quality, confidence, coverage, diversity. No evidence = unavailable, and a gap.
- Refuse secret-shaped input without echo. Synthetic evidence is labeled synthetic and weighs least."""


def _board(board_json):
    B.reject_secret_shaped(board_json, "board_json")
    return B.validate_board(json.loads(board_json))


def add_evidence(board_json: str, task_id: str, claim: str,
                 source: str, confidence: float) -> str:
    """Add supplied evidence to a task; returns updated board+result."""
    b = _board(board_json)
    out = B.add_evidence(b, task_id, claim, source, confidence)
    return json.dumps({"result": out, "board": b}, default=str)


def evidence_gaps(board_json: str) -> str:
    """Tasks with no or weak evidence."""
    return json.dumps(B.gaps(_board(board_json)), default=str)


def evidence_scores(board_json: str) -> str:
    """Evidence-quality score per task (unavailable if none)."""
    b = _board(board_json)
    return json.dumps([B.evidence_score(t) for t in b["tasks"]],
                      default=str)


def source_quality(source: str) -> str:
    """Deterministic source-quality weight and label."""
    q, label = B.source_quality(source)
    return json.dumps({"source": source, "quality": q, "label": label})


_FUNCS = [add_evidence, evidence_gaps, evidence_scores, source_quality]

try:
    from langchain_core.tools import tool
    TOOLS = [tool(f) for f in _FUNCS]
except ImportError:
    TOOLS = list(_FUNCS)
