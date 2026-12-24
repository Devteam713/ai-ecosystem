"""Secret-shape refusal. PAPER ONLY: this tool never handles seeds,
private keys, API keys or wallet/exchange credentials. Input that looks
like a secret is refused before parsing, and the value is never echoed.
"""
from __future__ import annotations

import re


class SecretRefused(ValueError):
    """Input looks like a secret; refused, never echoed (CLI exit 2)."""


_MSG = ("refused: input appears to contain a seed phrase, private key or "
        "credential. This tool is paper-only and never accepts secrets - "
        "remove it and supply only dates, assets, quantities, prices and "
        "fees. If that secret was shared anywhere else, treat it as "
        "compromised and move funds with a fresh wallet.")

_STRONG = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b[xX]prv[A-Za-z0-9]{20,}\b"),          # extended private key
    re.compile(r"\b0x[0-9a-fA-F]{64}\b"),                # 32-byte hex key
    re.compile(r"\b[0-9a-fA-F]{64}\b"),                  # bare 32-byte hex
    re.compile(r"(?i)\b(seed[ _-]?phrase|mnemonic|private[ _-]?key|"
               r"secret[ _-]?key|api[ _-]?secret)\b\s*[:=]\s*\S+"),
)
_SECRET_FIELDS = {
    "seed", "seed_phrase", "mnemonic", "private_key", "secret",
    "secret_key", "api_key", "api_secret", "password", "passphrase",
    "wallet_password", "keystore", "xprv",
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


def scan_cell(value) -> None:
    if isinstance(value, str):
        scan_text(value, mnemonic=True)
