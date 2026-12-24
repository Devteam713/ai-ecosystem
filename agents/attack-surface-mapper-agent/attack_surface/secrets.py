"""Secret-shaped value refusal.

Engagement/asset files should never carry credentials. Any string value
that looks like a secret (key/token/password assignment, bearer token,
private-key header, well-known token prefix) is refused: replaced with a
marker, counted, and never echoed in any output. The original value is
not stored anywhere by this agent.
"""
from __future__ import annotations

import re

REFUSED = "[refused: secret-shaped value not stored or echoed]"

_PATTERNS = [
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|"
               r"client[_-]?secret|password|passwd|secret|private[_-]?key|"
               r"seed[_-]?phrase|mnemonic)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{12,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"),
]


def is_secret_shaped(value) -> bool:
    if not isinstance(value, str):
        return False
    return any(p.search(value) for p in _PATTERNS)


def scrub(obj, counter: list | None = None):
    """Deep-copy obj with secret-shaped strings replaced by REFUSED.
    counter, if given, is a one-element list incremented per refusal."""
    if isinstance(obj, str):
        if is_secret_shaped(obj):
            if counter is not None:
                counter[0] += 1
            return REFUSED
        return obj
    if isinstance(obj, dict):
        return {k: scrub(v, counter) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v, counter) for v in obj]
    return obj
