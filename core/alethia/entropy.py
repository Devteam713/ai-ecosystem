"""Linguistic entropy measurement (SX-02).

Pure, deterministic shape statistics over input text. Shannon entropy is
computed over characters and over whitespace-separated tokens. The band
labels are HEURISTIC calibrations, not semantic judgments:

- ``short``: fewer than 40 characters — too little text for a stable
  entropy reading, so no entropy penalty is applied.
- ``empty``: no characters at all — nothing measured, no penalty.
- ``low``: bits per character below 2.5 — degenerate or highly
  repetitive text (e.g. the same token pasted hundreds of times).
- ``high``: bits per character above 5.5 — near-random or encoded-looking
  text (e.g. a long base64-style blob). Ordinary English prose sits
  around 4.0-4.7 bits per character.
- ``normal``: everything else.

A low or high band is an anomaly flag, never proof of malice: compressed
data, code, and non-English prose can all land outside the band. The
policy layer (decision.py) decides what a band means; this module only
measures.

All outputs are aggregate numbers. No input text, token, or substring is
retained in the result.
"""

from __future__ import annotations

import math
import re

SCHEMA_VERSION = "alethia/entropy/1.0"

# Minimum length for a stable character-entropy reading.
_MIN_CHARS = 40
# Band edges in bits per character (heuristic calibration, see docstring).
_LOW_EDGE = 2.5
_HIGH_EDGE = 5.5

_WORDLIKE = re.compile(r"^[A-Za-z][A-Za-z'\-]*[A-Za-z]$|^[A-Za-z]$")
_STRIP_CHARS = " \t\n\r\"'“”‘’`.,;:!?()[]{}<>/\\|@#$%^&*_+=~"


def _is_wordlike(token: str) -> bool:
    """A token shaped like an ordinary word: strip sentence punctuation,
    then require 1-20 letters (internal apostrophe/hyphen allowed).
    Length cap keeps long encoded blobs non-wordlike even if they end
    in padding characters."""
    core = token.strip(_STRIP_CHARS)
    return 1 <= len(core) <= 20 and bool(_WORDLIKE.match(core))


def _shannon_bits(items) -> float:
    """Shannon entropy in bits over a sequence of hashable items."""
    total = len(items)
    if total == 0:
        return 0.0
    counts: dict = {}
    for item in items:
        counts[item] = counts.get(item, 0) + 1
    entropy = 0.0
    for count in counts.values():
        p = count / total
        entropy -= p * math.log2(p)
    return entropy


def measure_text(text: str) -> dict:
    """Measure one text. Returns a versioned, content-free measurement."""
    if not isinstance(text, str):
        text = ""
    tokens = text.split()
    char_count = len(text)
    token_count = len(tokens)
    if char_count == 0:
        band = "empty"
        measured = False
    elif char_count < _MIN_CHARS:
        band = "short"
        measured = False
    else:
        measured = True
        bits = _shannon_bits(text)
        if bits < _LOW_EDGE:
            band = "low"
        elif bits > _HIGH_EDGE:
            band = "high"
        else:
            band = "normal"
    wordlike = sum(1 for tok in tokens if _is_wordlike(tok))
    wordlike_fraction = (wordlike / token_count) if token_count else 1.0
    unique_ratio = (len(set(tokens)) / token_count) if token_count else 1.0
    token_lengths = [len(tok) for tok in tokens]
    return {
        "schema_version": SCHEMA_VERSION,
        "measured": measured,
        "char_count": char_count,
        "token_count": token_count,
        "bits_per_char": round(_shannon_bits(text), 4),
        "bits_per_token": round(_shannon_bits(tokens), 4),
        "unique_token_ratio": round(unique_ratio, 4),
        "mean_token_length": round(
            sum(token_lengths) / token_count, 4
        )
        if token_count
        else 0.0,
        "max_token_length": max(token_lengths) if token_lengths else 0,
        "wordlike_fraction": round(wordlike_fraction, 4),
        "band": band,
    }


def measure_texts(texts) -> dict:
    """Measure several texts as one joined input (single space join)."""
    joined = " ".join(t for t in texts if isinstance(t, str))
    return measure_text(joined)
