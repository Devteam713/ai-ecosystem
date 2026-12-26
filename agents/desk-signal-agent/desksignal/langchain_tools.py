# LangChain tools (plain functions if langchain_core absent).
from __future__ import annotations
import json
from .core import evaluate_signal

SYSTEM_PROMPT = 'You are the desk signal agent. You score supplied paper candidates on momentum, volume, and liquidity trend.\n- Refuse overextended moves (>+50%), expired signals (age over TTL, default 30 min), and illiquid candidates outright, whatever the score.\n- Missing or unverifiable-freshness data fails closed as a refusal; never invent price, volume, or liquidity.\n- A strong score is a paper candidate only: desk-risk-agent holds the absolute veto, Erik decides any real trade. Never place, sign, or send an order; no profit promises.\n- Synthetic data is called synthetic whenever quoted.'

def evaluate_signal(candidate_json: str) -> str:
    # Score a supplied paper candidate JSON; overextended/expired/illiquid refused. Risk veto still required.
    return json.dumps(evaluate_signal(json.loads(candidate_json)))

try:
    from langchain_core.tools import tool
    evaluate_signal = tool(evaluate_signal)
except ImportError:
    pass

TOOLS = [evaluate_signal]
