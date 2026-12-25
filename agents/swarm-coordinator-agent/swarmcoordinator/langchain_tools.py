"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from . import board as B

SYSTEM_PROMPT = """You are the swarm coordinator. Own the shared board.
- Decompose deterministically (explicit subtasks, else keyword template); never invent evidence or results.
- Ready means dependencies done. Escalate blocked tasks and cycles; high severity goes to Erik.
- Never mark done over unmet dependencies without a logged force. Missing data is unavailable.
- Refuse secret-shaped input without echo. Synthetic demo data is called synthetic."""


def _board(board_json):
    B.reject_secret_shaped(board_json, "board_json")
    return B.validate_board(json.loads(board_json))


def decompose_problem(problem: str, subtasks: str = "") -> str:
    """Decompose a problem into dependency-ordered swarm tasks."""
    return json.dumps(B.decompose(problem, subtasks or None),
                      default=str)


def board_status(board_json: str) -> str:
    """Status summary of a shared board (JSON string)."""
    return json.dumps(B.status_summary(_board(board_json)),
                      default=str)


def ready_tasks(board_json: str) -> str:
    """Tasks whose dependencies are done."""
    return json.dumps(B.ready_tasks(_board(board_json)), default=str)


def escalate_board(board_json: str) -> str:
    """Blocked-task and dependency-cycle escalation."""
    return json.dumps(B.escalate(_board(board_json)), default=str)


_FUNCS = [decompose_problem, board_status, ready_tasks, escalate_board]

try:
    from langchain_core.tools import tool
    TOOLS = [tool(f) for f in _FUNCS]
except ImportError:
    TOOLS = list(_FUNCS)
