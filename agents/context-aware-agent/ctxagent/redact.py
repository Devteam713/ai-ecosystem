"""Secret-shape redaction. Local only; applied on ingest and again in packs.

Redaction is shape-based, not a guarantee: it catches common credential,
card and SSN shapes so context packs can be shared with an agent without
carrying obvious secrets. It never stores the original value.
"""
from __future__ import annotations

import re

_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("private_key", re.compile(
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
        re.S)),
    ("credential_assignment", re.compile(
        r"(?i)\b(api[_-]?key|secret|password|passwd|token|private[_-]?key|"
        r"access[_-]?key|auth)\s*[:=]\s*['\"]?[^\s'\"]{8,}")),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{12,}")),
    ("known_token_prefix", re.compile(
        r"\b(?:sk-[A-Za-z0-9_\-]{16,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|"
        r"github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9\-]{10,}|"
        r"AKIA[0-9A-Z]{16})\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("bare_hex_token", re.compile(r"\b[0-9a-fA-F]{64}\b")),
]
_CARD = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")


def _luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def redact(text: str) -> tuple[str, int, list[str]]:
    """Return (redacted_text, count, kinds). Original values are dropped."""
    if not text:
        return text or "", 0, []
    count, kinds = 0, []
    out = text
    for kind, pat in _PATTERNS:
        def _sub(m, kind=kind):
            nonlocal count
            count += 1
            kinds.append(kind)
            # Keep the key name for assignments so context stays readable.
            head = m.group(0).split("=")[0].split(":")[0].strip() \
                if kind == "credential_assignment" else ""
            return f"{head}=[REDACTED:{kind}]" if head else f"[REDACTED:{kind}]"
        out = pat.sub(_sub, out)

    def _card(m):
        nonlocal count
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19 and _luhn_ok(digits):
            count += 1
            kinds.append("card_number")
            return "[REDACTED:card_number]"
        return m.group(0)

    out = _CARD.sub(_card, out)
    return out, count, kinds


def redact_obj(obj):
    """Redact every string in a nested dict/list. Returns (obj, count)."""
    if isinstance(obj, str):
        text, n, _ = redact(obj)
        return text, n
    if isinstance(obj, dict):
        total, out = 0, {}
        for k, v in obj.items():
            out[k], n = redact_obj(v)
            total += n
        return out, total
    if isinstance(obj, list):
        total, out = 0, []
        for v in obj:
            rv, n = redact_obj(v)
            out.append(rv)
            total += n
        return out, total
    return obj, 0
