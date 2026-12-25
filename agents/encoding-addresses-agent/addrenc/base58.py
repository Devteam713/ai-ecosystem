"""Base58Check encode/decode/validate (Bitcoin-style).

Checksum = first 4 bytes of double-SHA256(version || payload).
No key handling: payloads are opaque bytes; WIF/private-key-shaped
strings are refused by the guard before they reach here.
"""
from __future__ import annotations

import hashlib

from .guard import InputError, parse_hex, reject_secret_shaped

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_INDEX = {c: i for i, c in enumerate(ALPHABET)}


def _b58encode(raw: bytes) -> str:
    zeros = len(raw) - len(raw.lstrip(b"\x00"))
    n = int.from_bytes(raw, "big") if raw.strip(b"\x00") else 0
    chars = ""
    while n:
        n, rem = divmod(n, 58)
        chars = ALPHABET[rem] + chars
    return "1" * zeros + chars


def _b58decode(text: str) -> bytes:
    reject_secret_shaped(text, "base58 input")
    if not text or any(c not in _INDEX for c in text):
        raise InputError("not valid base58 (alphabet excludes 0, O, I, l)")
    zeros = len(text) - len(text.lstrip("1"))
    n = 0
    for c in text:
        n = n * 58 + _INDEX[c]
    body = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    return b"\x00" * zeros + body


def _checksum(body: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4]


def base58check_encode(version_hex, payload_hex):
    version = parse_hex(version_hex, "version")
    if len(version) > 4:
        raise InputError("version must be 1-4 bytes")
    payload = parse_hex(payload_hex, "payload")
    body = version + payload
    return {"encoded": _b58encode(body + _checksum(body)),
            "version_hex": version.hex(), "payload_hex": payload.hex(),
            "checksum": "first 4 bytes of double-sha256(version||payload)"}


def base58check_decode(text):
    raw = _b58decode(text.strip() if isinstance(text, str) else text)
    if len(raw) < 5:
        raise InputError("too short for base58check (version+payload+4B "
                         "checksum)")
    body, check = raw[:-4], raw[-4:]
    valid = _checksum(body) == check
    return {"valid_checksum": valid,
            "version_hex": body[:1].hex() if valid else None,
            "payload_hex": body[1:].hex() if valid else None,
            "note": ("Version byte split assumes 1-byte version (e.g. "
                     "Bitcoin mainnet 0x00 P2PKH / 0x05 P2SH); payload "
                     "is opaque bytes, no key handling."
                     if valid else
                     "Checksum mismatch: not a valid base58check "
                     "string (typo or different encoding).")}
