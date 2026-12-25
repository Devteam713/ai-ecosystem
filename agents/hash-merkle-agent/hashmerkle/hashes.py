"""Hash functions over supplied input. Pure stdlib + pure-Python Keccak.

Note: hashlib.sha3_256 is FIPS 202 SHA3-256, NOT Keccak-256. Ethereum
uses Keccak-256 (see keccak.py). Both are offered, labeled, because
confusing them is a classic integration bug.
"""
from __future__ import annotations

import hashlib

from .guard import InputError, parse_hex, reject_secret_shaped
from .keccak import keccak256

ALGORITHMS = ("sha256", "double-sha256", "sha3-256", "keccak256")


def digest(algorithm, data: bytes) -> bytes:
    if algorithm == "sha256":
        return hashlib.sha256(data).digest()
    if algorithm == "double-sha256":  # Bitcoin-style hash256
        return hashlib.sha256(hashlib.sha256(data).digest()).digest()
    if algorithm == "sha3-256":
        return hashlib.sha3_256(data).digest()
    if algorithm == "keccak256":
        return keccak256(data)
    raise InputError(f"algorithm must be one of {', '.join(ALGORITHMS)}")


def hash_input(algorithm, text=None, hex_data=None):
    if (text is None) == (hex_data is None):
        raise InputError("supply exactly one of --text or --hex")
    if text is not None:
        reject_secret_shaped(text, "text")
        data, source = text.encode(), "text (utf-8)"
    else:
        data, source = parse_hex(hex_data, "hex"), "hex bytes"
    out = {"algorithm": algorithm, "input_source": source,
           "input_bytes": len(data), "digest_hex": digest(algorithm, data).hex()}
    if algorithm == "keccak256":
        out["note"] = ("Keccak-256 (original padding), not FIPS SHA3-256; "
                       "hashlib.sha3_256 would give a different digest")
    if algorithm == "sha3-256":
        out["note"] = ("FIPS 202 SHA3-256, not Keccak-256; Ethereum uses "
                       "Keccak-256 and would give a different digest")
    return out


def hash_all(text=None, hex_data=None):
    return {"digests": {a: hash_input(a, text, hex_data)["digest_hex"]
                        for a in ALGORITHMS},
            "note": "sha3-256 (FIPS) and keccak256 differ by design"}
