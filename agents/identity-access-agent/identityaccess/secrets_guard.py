"""Secret-shape refusal guard. HARD BOUNDARY: this agent stores account
REFERENCES only. Any input carrying a secret/credential value is refused
outright, and the value is NEVER echoed in errors, logs, or output --
only the field name, row, and pattern kind are reported."""
from __future__ import annotations

import re


class SecretRefused(ValueError):
    """Raised when input contains a secret-shaped value. Message is
    value-free by construction."""


# Field names that must never carry a value into this agent.
SECRET_FIELD_NAMES = {
    "password", "passwd", "pwd", "passphrase", "secret", "client_secret",
    "api_key", "apikey", "api_token", "access_token", "refresh_token",
    "auth_token", "token", "private_key", "secret_key", "seed",
    "seed_phrase", "mnemonic", "recovery_phrase", "recovery_code",
    "backup_code", "otp", "totp", "totp_secret", "mfa_secret",
    "credential", "credentials", "session", "session_id", "cookie",
    "authorization", "bearer", "ssh_key", "signing_key", "encryption_key",
    "aws_secret_access_key", "pin",
}

# (kind, pattern) -- kinds are safe to report; matched text never is.
_PATTERNS = [
    ("pem_private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_access_key_id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"
                                r"|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("openai_style_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"
                       r"\.[A-Za-z0-9_-]{8,}\b")),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{16,}")),
    ("hex_private_key", re.compile(r"\b0x[0-9a-fA-F]{64}\b")),
    ("credential_assignment",
     re.compile(r"(?i)\b(?:password|passwd|secret|api[_-]?key|token|"
                r"private[_-]?key)\s*[:=]\s*\S+")),
    ("url_embedded_credentials",
     re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s:@]+@", re.I)),
]

_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                   r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ].*)?$")


def _norm_field(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def _looks_high_entropy(value: str) -> bool:
    """Long mixed-class token with no spaces: likely a key/secret.
    UUIDs, emails, dates, and plain identifiers are exempt."""
    v = value.strip()
    if len(v) < 32 or " " in v or _UUID.match(v) or _EMAIL.match(v) \
            or _DATE.match(v):
        return False
    classes = sum(bool(re.search(p, v)) for p in
                  (r"[a-z]", r"[A-Z]", r"[0-9]", r"[^A-Za-z0-9]"))
    # 32+ chars spanning all 4 classes, or 40+ spanning 3+, is token-shaped;
    # ordinary references (ids, names, paths) do not look like that.
    return (len(v) >= 32 and classes == 4) or (len(v) >= 40 and classes >= 3)


def scan_value(value, field: str = "value", row=None) -> None:
    """Raise SecretRefused if `value` is secret-shaped. Never echoes it."""
    if value is None or isinstance(value, (bool, int, float)):
        return
    text = str(value)
    if not text.strip():
        return
    where = f"field '{field}'" + (f" row {row}" if row is not None else "")
    if _norm_field(field) in SECRET_FIELD_NAMES:
        raise SecretRefused(
            f"refused: {where} is a credential field; this agent stores "
            "account references only, never secret values (value not shown)")
    for kind, pat in _PATTERNS:
        if pat.search(text):
            raise SecretRefused(
                f"refused: secret-shaped value ({kind}) in {where}; "
                "remove credentials before supplying data (value not shown)")
    if _looks_high_entropy(text):
        raise SecretRefused(
            f"refused: high-entropy token-shaped value in {where}; "
            "this agent stores account references only (value not shown)")


def scan_record(record: dict, row=None) -> None:
    for field, value in record.items():
        scan_value(value, field=str(field), row=row)


def scan_text(text: str, field: str = "input") -> None:
    scan_value(text, field=field)
