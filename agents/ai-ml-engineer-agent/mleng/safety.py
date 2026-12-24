"""Secret-shape refusal. This tool records model/eval/experiment
records only; it never trains, deploys, or accepts credentials.
Input that looks like a secret (API key, private key, seed phrase,
connection string with password) is refused before parsing, never
echoed.
"""
from __future__ import annotations

import re


class SecretRefused(ValueError):
    """Input looks like a secret; refused, never echoed (CLI exit 2)."""


_MSG = ("refused: input appears to contain a credential, connection "
        "string with password, private key or seed phrase. This tool "
        "stores model registry, eval and experiment records only and "
        "never accepts secrets - reference credentials by name "
        "(e.g. 'env:MODEL_API_KEY' "
        "as a name, without the value) and remove the secret. If that "
        "secret was shared anywhere else, treat it as compromised and "
        "rotate it.")

_STRONG = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b[xX]prv[A-Za-z0-9]{20,}\b"),          # extended private key
    re.compile(r"\b0x[0-9a-fA-F]{64}\b"),                # 32-byte hex key
    re.compile(r"\b[0-9a-fA-F]{64}\b"),                  # bare 32-byte hex
    # scheme://user:password@host connection strings
    re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s/:@]+:[^\s/@]+@"),
    re.compile(r"(?i)\b(seed[ _-]?phrase|mnemonic|private[ _-]?key|"
               r"secret[ _-]?key|api[ _-]?secret|api[ _-]?key|password|"
               r"passwd|access[ _-]?token)\b\s*[:=]\s*\S+"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),            # sk- style API keys
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),             # GitHub tokens
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),                 # AWS access key id
)
_SECRET_FIELDS = {
    "seed", "seed_phrase", "mnemonic", "private_key", "secret",
    "secret_key", "api_key", "api_secret", "password", "passphrase",
    "passwd", "access_token", "connection_string", "database_url",
    "dsn", "credentials", "keystore", "xprv",
}
_WORD = re.compile(r"^[a-z]{3,8}$")


def _mnemonic_like(text: str) -> bool:
    words = text.strip().lower().split()
    return (len(words) in (12, 15, 18, 21, 24)
            and all(_WORD.match(w) for w in words))


def scan_text(text: str, *, mnemonic: bool = False) -> None:
    """Raise SecretRefused if text is secret-shaped. Never echoes it."""
    if not text:
        return
    for pat in _STRONG:
        if pat.search(text):
            raise SecretRefused(_MSG)
    if mnemonic and _mnemonic_like(text):
        raise SecretRefused(_MSG)


def scan_field_name(name: str) -> None:
    norm = re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")
    if norm in _SECRET_FIELDS:
        raise SecretRefused(_MSG)


def scan_value(value) -> None:
    """Recursively scan parsed JSON: field names and string values."""
    if isinstance(value, dict):
        for k, v in value.items():
            scan_field_name(k)
            scan_value(v)
    elif isinstance(value, list):
        for v in value:
            scan_value(v)
    elif isinstance(value, str):
        scan_text(value, mnemonic=True)
