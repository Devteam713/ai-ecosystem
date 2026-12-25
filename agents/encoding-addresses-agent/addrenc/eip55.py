"""EIP-55 mixed-case checksum addresses (uses pure-Python Keccak-256).

Checksum: hex address lowercased, Keccak-256 of its ASCII form; each
hex letter is uppercased where the corresponding hash nibble >= 8.
An all-lower or all-upper address carries NO checksum -- reported as
such, never as 'valid checksum'.
"""
from __future__ import annotations

import re

from .guard import InputError, reject_secret_shaped
from .keccak import keccak256


def _addr_hex(text):
    reject_secret_shaped(text, "address")
    if not isinstance(text, str):
        raise InputError("address must be a string")
    t = text.strip()
    if t.lower().startswith("0x"):
        t = t[2:]
    if not re.fullmatch(r"[0-9a-fA-F]{40}", t):
        raise InputError("address must be 40 hex chars (20 bytes), "
                         "optional 0x prefix")
    return t


def eip55_checksum(text):
    lower = _addr_hex(text).lower()
    digest = keccak256(lower.encode()).hex()
    out = "".join(c.upper() if c in "abcdef" and int(digest[i], 16) >= 8
                  else c for i, c in enumerate(lower))
    return {"checksummed": "0x" + out, "lowercase": "0x" + lower,
            "standard": "EIP-55 (keccak256 of lowercase ASCII hex)"}


def eip55_validate(text):
    raw = _addr_hex(text)
    expected = eip55_checksum(raw)["checksummed"][2:]
    has_checksum = raw != raw.lower() and raw != raw.upper()
    return {"address": "0x" + raw,
            "has_eip55_checksum": has_checksum,
            "valid_checksum": (raw == expected) if has_checksum else None,
            "expected_checksummed": "0x" + expected,
            "note": ("Mixed-case: checksum checked." if has_checksum else
                     "All-lower/all-upper: carries no EIP-55 checksum, "
                     "so validity is unavailable (None), not true.")}
