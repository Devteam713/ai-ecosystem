"""Bech32 decode + checksum validation (BIP173). Decode-only:
validates structure/checksum and reports HRP + data values; witness
program interpretation is labeled, not assumed."""
from __future__ import annotations

from .guard import InputError, reject_secret_shaped

CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_INDEX = {c: i for i, c in enumerate(CHARSET)}


def _polymod(values):
    chk, gen = 1, [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD,
                   0x2A1462B3]
    for v in values:
        top = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ v
        for i in range(5):
            if (top >> i) & 1:
                chk ^= gen[i]
    return chk


def _hrp_expand(hrp):
    return [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]


def bech32_decode(text):
    reject_secret_shaped(text, "bech32 input")
    if not isinstance(text, str) or not text:
        raise InputError("bech32 input must be a non-empty string")
    t = text.strip()
    if t.lower() != t and t.upper() != t:
        raise InputError("bech32 must be all-lower or all-upper case")
    t = t.lower()
    if len(t) > 90:
        raise InputError("bech32 string longer than 90 chars (BIP173)")
    pos = t.rfind("1")
    if pos < 1 or pos + 7 > len(t):
        raise InputError("no valid bech32 separator/checksum position")
    hrp, data_part = t[:pos], t[pos + 1:]
    if any(ord(c) < 33 or ord(c) > 126 for c in hrp):
        raise InputError("invalid HRP characters")
    if any(c not in _INDEX for c in data_part):
        raise InputError("invalid bech32 data characters")
    data = [_INDEX[c] for c in data_part]
    valid = _polymod(_hrp_expand(hrp) + data) == 1
    out = {"valid_checksum": valid, "hrp": hrp,
           "data_values": data[:-6] if valid else None,
           "standard": "BIP173 bech32 (polymod constant 1; bech32m/"
                       "BIP350 uses a different constant and will "
                       "report invalid here)"}
    if valid and data:
        out["first_data_value_note"] = (
            "For SegWit addresses the first data value is the witness "
            "version; interpretation beyond checksum/HRP is the "
            "caller's protocol.")
    return out
