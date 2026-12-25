"""Address-type detection from encoding shape + checksum validation.

Detection is by structure/checksum only. A valid checksum means the
string is well-formed for that encoding; it does not prove the
address is controlled by anyone, funded, or safe to send to.
"""
from __future__ import annotations

import re

from .base58 import base58check_decode
from .bech32 import bech32_decode
from .eip55 import eip55_validate
from .guard import InputError, reject_secret_shaped


def detect_address(text):
    reject_secret_shaped(text, "address")
    if not isinstance(text, str) or not text.strip():
        raise InputError("address must be a non-empty string")
    t = text.strip()
    candidates = []
    if re.fullmatch(r"(0x)?[0-9a-fA-F]{40}", t):
        v = eip55_validate(t)
        candidates.append({"type": "ethereum-style 20-byte hex",
                           "eip55": v})
    if re.match(r"(?i)^(bc1|tb1|bcrt1)", t):
        try:
            d = bech32_decode(t)
            candidates.append({"type": "bech32 (BIP173)", "decode": d})
        except InputError as exc:
            candidates.append({"type": "bech32-shaped, invalid",
                               "error": str(exc)})
    if re.fullmatch(r"[13][1-9A-HJ-NP-Za-km-z]{25,34}", t):
        d = base58check_decode(t)
        version = d.get("version_hex")
        kind = {"00": "P2PKH (version 0x00)",
                "05": "P2SH (version 0x05)"}.get(version,
                                                 "base58check, other "
                                                 "version")
        candidates.append({"type": f"bitcoin base58check {kind}",
                           "decode": d})
    if not candidates:
        return {"input_shape": "unrecognized",
                "candidates": [],
                "note": ("No known encoding matched. Unrecognized is "
                         "reported, not guessed; check for typos or a "
                         "different chain's format.")}
    return {"input_shape": "recognized", "candidates": candidates,
            "note": ("Well-formed encoding/checksum only -- does not "
                     "prove control, funding, or safety to send to. "
                     "Verify the full address out-of-band before "
                     "any transfer.")}
