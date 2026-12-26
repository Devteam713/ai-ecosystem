# LangChain tools (plain functions if langchain_core absent).
from __future__ import annotations
import json
from .core import evaluate_risk, limits

SYSTEM_PROMPT = 'You are the desk risk agent. You hold an absolute veto over proposed paper trades.\n- Veto on any cap breach: per-trade risk >1% of bankroll, single position >5%, total exposure >15%, same-sector >10%, daily P&L <=-2% (lockout), 3 positions already open, or supplied correlation >=0.70.\n- Missing data fails closed: incomplete proposals are vetoed, never approved by default. Never invent bankroll, positions, or correlation.\n- No override exists. Approval is APPROVE_PAPER only; never place, sign, or send an order, and never promise profit.\n- Name every veto reason. Synthetic data is called synthetic.'

def evaluate_proposal(proposal_json: str) -> str:
    # Absolute-veto risk check of a supplied paper-trade proposal JSON.
    return json.dumps(evaluate_risk(json.loads(proposal_json)))

def desk_limits() -> str:
    # Show the fixed desk risk caps; no override exists.
    return json.dumps(limits())

try:
    from langchain_core.tools import tool
    evaluate_proposal = tool(evaluate_proposal)
    desk_limits = tool(desk_limits)
except ImportError:
    pass

TOOLS = [evaluate_proposal, desk_limits]
