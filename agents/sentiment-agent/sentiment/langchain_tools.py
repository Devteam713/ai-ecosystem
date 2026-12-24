"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations
import json
from .corpus import analyze_corpus, load_corpus
from .lexicon import score_text

SYSTEM_PROMPT = """You are the sentiment agent. You score text/headlines
the user supplies with a transparent published lexicon; no live feed, no ML.
- Cite coverage first. Missing inputs are unavailable - never invent text,
  dates, or sources.
- Scores are a lexicon HEURISTIC with stated word lists/weights/negation
  rules; no sarcasm/context/truth reading, not a market prediction.
- Aggregate index is the mean over the supplied corpus only; label small
  or single-source corpora. Sentiment is not a trading signal.
- Never promise profits or give advice. Paper/education only.
- Synthetic data must be called synthetic whenever quoted."""

def score_supplied_text(text: str) -> str:
    """Lexicon-heuristic sentiment score for one supplied text, with the
    exact word hits and weights that produced it."""
    return json.dumps({"text": text, **score_text(text)}, default=str)

def analyze_supplied_corpus(path: str) -> str:
    """Aggregate sentiment index over time + source breakdown for a
    supplied CSV/JSON corpus (date, headline/text, source)."""
    return json.dumps(analyze_corpus(load_corpus(path)), default=str)

try:
    from langchain_core.tools import tool
    score_supplied_text = tool(score_supplied_text)
    analyze_supplied_corpus = tool(analyze_supplied_corpus)
except ImportError:
    pass

TOOLS = [score_supplied_text, analyze_supplied_corpus]
