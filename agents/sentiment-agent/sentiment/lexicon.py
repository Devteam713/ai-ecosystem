"""Transparent lexicon. Weights are heuristic, hand-set, and published
here in full so any score can be audited word by word. Not ML, not
trained, no external corpus. Finance-flavored English only."""
from __future__ import annotations
import math, re

POSITIVE = {
    "beat": 2, "beats": 2, "surge": 2, "surges": 2, "soar": 2, "soars": 2,
    "rally": 2, "rallies": 2, "record": 1, "growth": 1, "grow": 1,
    "grows": 1, "profit": 1, "profits": 1, "gain": 1, "gains": 1,
    "rise": 1, "rises": 1, "rising": 1, "jump": 2, "jumps": 2,
    "upgrade": 2, "upgraded": 2, "bullish": 2, "optimistic": 1,
    "strong": 1, "strength": 1, "win": 1, "wins": 1, "breakthrough": 2,
    "approval": 1, "approved": 1, "expand": 1, "expansion": 1,
    "dividend": 1, "buyback": 1, "outperform": 2, "exceeds": 2,
    "exceeded": 2, "recovery": 1, "recover": 1, "boost": 1, "boosts": 1,
    "positive": 1, "upbeat": 1, "momentum": 1, "all-time": 1,
}
NEGATIVE = {
    "miss": -2, "misses": -2, "missed": -2, "plunge": -2, "plunges": -2,
    "crash": -3, "crashes": -3, "fall": -1, "falls": -1, "falling": -1,
    "drop": -1, "drops": -1, "decline": -1, "declines": -1,
    "downgrade": -2, "downgraded": -2, "bearish": -2, "pessimistic": -1,
    "weak": -1, "weakness": -1, "loss": -1, "losses": -1, "lawsuit": -2,
    "fraud": -3, "bankruptcy": -3, "default": -2, "layoffs": -2,
    "cut": -1, "cuts": -1, "warning": -1, "warns": -1, "risk": -1,
    "risks": -1, "negative": -1, "slump": -2, "tumble": -2, "tumbles": -2,
    "selloff": -2, "recession": -2, "probe": -1, "investigation": -1,
    "delay": -1, "delays": -1, "halt": -1, "halted": -1, "recall": -1,
}
NEGATORS = {"not", "no", "never", "without", "fails", "fail", "failed",
            "isn't", "aren't", "wasn't", "don't", "doesn't", "didn't"}
INTENSIFIERS = {"very": 1.5, "sharply": 1.5, "strongly": 1.5,
                "massively": 2.0, "slightly": 0.5, "mildly": 0.5}

_TOKEN = re.compile(r"[a-z]+(?:[-'][a-z]+)?")

def tokenize(text):
    return _TOKEN.findall(str(text).lower())

def score_text(text):
    """Score one document. Raw = sum of lexicon weights with negation
    (flip next scored word within 3 tokens) and intensifier scaling.
    Normalized score = raw / sqrt(raw^2 + 4), in (-1, 1)."""
    tokens = tokenize(text)
    hits, raw, negate_until, multiplier = [], 0.0, -1, 1.0
    for i, tok in enumerate(tokens):
        if tok in NEGATORS:
            negate_until = i + 3
            continue
        if tok in INTENSIFIERS:
            # "sharply rise" (before) or "rise sharply" (immediately after)
            if hits and hits[-1].get("_index") == i - 1:
                extra = hits[-1]["applied"] * (INTENSIFIERS[tok] - 1.0)
                raw += extra
                hits[-1]["applied"] = round(hits[-1]["applied"] + extra, 3)
                hits[-1]["intensifier"] = INTENSIFIERS[tok]
            else:
                multiplier = INTENSIFIERS[tok]
            continue
        weight = POSITIVE.get(tok, NEGATIVE.get(tok))
        if weight is None:
            continue
        applied = weight * multiplier
        negated = i <= negate_until
        if negated:
            applied = -applied
        raw += applied
        hits.append({"word": tok, "weight": weight,
                     "applied": round(applied, 3), "negated": negated,
                     "intensifier": multiplier, "_index": i})
        multiplier = 1.0
    for h in hits:
        h.pop("_index", None)
    normalized = raw / math.sqrt(raw * raw + 4.0) if raw else 0.0
    label = ("positive" if normalized > 0.15 else
             "negative" if normalized < -0.15 else "neutral")
    return {"score": round(normalized, 4), "raw_weight": round(raw, 3),
            "label": label, "tokens": len(tokens),
            "lexicon_hits": hits, "hit_count": len(hits),
            "method": ("transparent lexicon heuristic (published word lists, "
                       "negation flips next scored word within 3 tokens, "
                       "intensifiers scale); NOT ML, no sarcasm/context"),
            "heuristic": True}

def lexicon_dump():
    return {"positive": POSITIVE, "negative": NEGATIVE,
            "negators": sorted(NEGATORS), "intensifiers": INTENSIFIERS,
            "note": "complete published word lists; weights are hand-set heuristics"}
