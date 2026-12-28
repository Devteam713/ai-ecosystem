"""Secret-shape refusal and IOC defanging helpers.

Defensive only: secret-shaped values are refused and never echoed back
(only a pattern category is reported). Indicator values are defanged
before they appear in any output; refanged forms exist only as
internal dedupe keys and are never printed.
"""
from __future__ import annotations

import re

_SECRET_PATTERNS = [
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("api_key_prefix", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}")),
    ("credential_assignment", re.compile(
        r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|"
        r"private[_-]?key|client[_-]?secret)\s*[:=]\s*\S+")),
]
_SECRET_FIELD = re.compile(
    r"(?i)(password|passwd|secret|api[_-]?key|access[_-]?token|"
    r"private[_-]?key|credential|seed[_-]?phrase|mnemonic)")


def secret_shape(value) -> str | None:
    """Return the pattern category if value looks secret-shaped, else None.
    The value itself is never returned or logged."""
    if not isinstance(value, str) or not value:
        return None
    for name, pat in _SECRET_PATTERNS:
        if pat.search(value):
            return name
    return None


def secret_field_name(field) -> bool:
    return bool(_SECRET_FIELD.search(str(field)))


def row_secret_category(raw: dict) -> str | None:
    """Category if any field name or value in a supplied row is
    secret-shaped. Caller must refuse the row without echoing it."""
    for k, v in raw.items():
        if secret_field_name(k) and v not in (None, ""):
            return "secret_named_field"
        cat = secret_shape(v if isinstance(v, str) else None)
        if cat:
            return cat
    return None


def defang(value) -> str:
    """Defang an indicator for safe display: hxxp(s), [.] for dots,
    [@] for @. Hash-like hex strings are left intact (not navigable)."""
    if value is None:
        return "unavailable"
    text = str(value).strip()
    if re.fullmatch(r"[0-9a-fA-F]{32}|[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", text):
        return text.lower()
    text = re.sub(r"(?i)^https://", "hxxps://", text)
    text = re.sub(r"(?i)^http://", "hxxp://", text)
    text = text.replace("@", "[@]").replace(".", "[.]")
    return text


def refang(value) -> str:
    """Normalize a possibly-defanged indicator for dedupe keys only.
    Never used for output."""
    text = str(value).strip().lower()
    text = re.sub(r"^hxxps://", "https://", text)
    text = re.sub(r"^hxxp://", "http://", text)
    return (text.replace("[.]", ".").replace("(.)", ".")
            .replace("[@]", "@").replace("[at]", "@"))


def scan_secrets(obj, forbidden_keys=()):
    """Category if secret-shaped anywhere, else None. Never returns value."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in forbidden_keys and v not in (None, "", [], {}):
                return "forbidden_supplied_content"
            if secret_field_name(k) and v not in (None, "", [], {}):
                return "secret_named_field"
            c = scan_secrets(v, forbidden_keys)
            if c:
                return c
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            c = scan_secrets(v, forbidden_keys)
            if c:
                return c
    elif isinstance(obj, str):
        return secret_shape(obj)
    return None

from datetime import date as _date
def parse_date(v):
    if not v or not isinstance(v, str):
        return None
    try:
        return _date.fromisoformat(v[:10])
    except ValueError:
        return None

def as_list(v):
    if v is None:
        return []
    if isinstance(v, list):
        return v
    if isinstance(v, str):
        return [x.strip() for x in v.split(",") if x.strip()]
    return [v]

def missing_fields(row, fields):
    return [f for f in fields if row.get(f) in (None, "", [], {})]
