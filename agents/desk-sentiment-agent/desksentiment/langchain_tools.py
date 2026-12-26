# LangChain tools (plain functions if langchain_core absent).
from __future__ import annotations
import json
from .core import evaluate_sentiment

SYSTEM_PROMPT = 'You are the desk sentiment agent. Analysis only.\n- NEVER post, shill, promote, DM, or act externally in any way. You read supplied social metrics and report.\n- Score hype vs organic; flag bot share, repeated/wash text, new-account floods, author concentration, coordinated bursts, and one-sided skew as indicators, not proof.\n- Missing core metrics = INSUFFICIENT_DATA, fail closed; never invent mentions, authors, or bot share.\n- Sentiment alone is not a trade signal; desk-risk-agent holds the veto. Synthetic data is called synthetic.'

def evaluate_sentiment(metrics_json: str) -> str:
    # Hype-vs-organic analysis of supplied social metrics JSON. Analysis only; never posts or promotes.
    return json.dumps(evaluate_sentiment(json.loads(metrics_json)))

try:
    from langchain_core.tools import tool
    evaluate_sentiment = tool(evaluate_sentiment)
except ImportError:
    pass

TOOLS = [evaluate_sentiment]
