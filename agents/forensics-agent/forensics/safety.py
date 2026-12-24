"""Safety helpers: defang IOCs in output, refuse secret-shaped values.

Defensive/authorized-only agent over supplied artifacts/data. Nothing here
connects to, resolves, fetches, or contacts anything. Secret-shaped values
are refused and never echoed back in errors or output.
"""
from __future__ import annotations
import re

# Secret-shaped patterns: credential assignments and well-known token shapes.
# A bare hash (md5/sha1/sha256 hex) is an artifact identifier, not a secret.
_SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}"),
    re.compile(r"(?i)\b(password|passwd|pwd|api[_-]?key|secret|token|"
               r"access[_-]?key|private[_-]?key)\s*[:=]\s*\S+"),
]

_TECHNIQUE_RE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")
_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
_EMAIL_RE = re.compile(r"\b[^\s@\"'<>]+@[^\s@\"'<>]+\.[^\s@\"'<>]+\b")
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_DOMAIN_RE = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|info|biz|"
                        r"example|local|internal|gov|edu|co|me|xyz|top|"
                        r"site|online|ru|cn|su)\b", re.I)


def contains_secret(value) -> bool:
    text = value if isinstance(value, str) else str(value or "")
    return any(p.search(text) for p in _SECRET_PATTERNS)


def refuse_secret(value, field: str) -> None:
    """Raise without echoing the value if it looks secret-shaped."""
    if value is not None and contains_secret(value):
        raise ValueError(
            f"{field} contains a secret-shaped value; refused and not "
            "stored or echoed (supply a redacted reference instead)")


def defang(value) -> str:
    """Defang a single IOC-ish value (URL/IP/domain/email). Hashes and
    ATT&CK technique ids are shown as-is."""
    v = str(value).strip()
    if re.fullmatch(r"[0-9a-fA-F]{32}|[0-9a-fA-F]{40}|[0-9a-fA-F]{64}|"
                    r"[0-9a-fA-F]{128}", v) or _TECHNIQUE_RE.fullmatch(v):
        return v
    v = re.sub(r"^https://", "hxxps://", v, flags=re.I)
    v = re.sub(r"^http://", "hxxp://", v, flags=re.I)
    v = v.replace("@", "[@]")
    head, sep, tail = v.partition("/")
    return head.replace(".", "[.]") + (sep + tail.replace(".", "[.]")
                                        if sep else "")


def sanitize_text(value) -> str:
    """Make free text safe for output: redact secret-shaped spans, defang
    URLs/emails/IPs/domains. ATT&CK technique ids stay readable."""
    if value is None:
        return None
    text = str(value)
    for pat in _SECRET_PATTERNS:
        text = pat.sub("[REDACTED-SECRET]", text)
    protected: list[str] = []

    def _protect(m):
        protected.append(m.group(0))
        return f"\x00{len(protected) - 1}\x00"

    text = _TECHNIQUE_RE.sub(_protect, text)
    text = _URL_RE.sub(lambda m: defang(m.group(0)), text)
    text = _EMAIL_RE.sub(lambda m: defang(m.group(0)), text)
    text = _IPV4_RE.sub(lambda m: defang(m.group(0)), text)
    text = _DOMAIN_RE.sub(lambda m: defang(m.group(0)), text)
    for i, original in enumerate(protected):
        text = text.replace(f"\x00{i}\x00", original)
    return text


def sanitize_obj(obj):
    """Recursively sanitize strings in dicts/lists for output."""
    if isinstance(obj, str):
        return sanitize_text(obj)
    if isinstance(obj, dict):
        return {k: sanitize_obj(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_obj(v) for v in obj]
    return obj
