"""Verify-only secp256k1 ECDSA. Pure Python, standard library only.

HARD BOUNDARY: this module verifies signatures against a supplied
public key. It never generates, accepts, stores, or echoes a private
key or seed, and it contains no signing operation at all. Secret-shaped
input is refused without echo (see guard.py).

Verification: given public point Q, message hash z (32 bytes), and
signature (r, s): w = s^-1 mod n, u1 = z*w, u2 = r*w, point
P = u1*G + u2*Q; valid iff P is not infinity and P.x mod n == r.
s-malleability: (r, n - s) also verifies for the same message/key, so
s > n/2 is flagged (BIP146 low-s rule) even when valid.
"""
from __future__ import annotations

import hashlib

from .guard import InputError, parse_hex, reject_secret_shaped

# secp256k1 domain parameters (SEC 2).
P_FIELD = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N_ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G_POINT = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
           0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % P_FIELD == 0:
        return None
    if p1 == p2:
        lam = (3 * x1 * x1) * pow(2 * y1, -1, P_FIELD) % P_FIELD
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P_FIELD) % P_FIELD
    x3 = (lam * lam - x1 - x2) % P_FIELD
    return x3, (lam * (x1 - x3) - y1) % P_FIELD


def _mul(k, point):
    result = None
    while k:
        if k & 1:
            result = _add(result, point)
        point = _add(point, point)
        k >>= 1
    return result


def parse_public_key(text):
    """Parse compressed (33B, 02/03) or uncompressed (65B, 04) pubkey hex.
    Returns (x, y). Anything else -- including a bare 32-byte value,
    which is private-key shaped in this context -- is refused."""
    raw = parse_hex(text, "public_key")
    if len(raw) == 32:
        raise InputError(
            "32-byte value refused: that is private-key shaped, and this "
            "agent is verify-only (supply a 33-byte compressed or 65-byte "
            "uncompressed public key)")
    if len(raw) == 33 and raw[0] in (2, 3):
        x = int.from_bytes(raw[1:], "big")
        if x >= P_FIELD:
            raise InputError("public key x coordinate out of range")
        y_sq = (pow(x, 3, P_FIELD) + 7) % P_FIELD
        y = pow(y_sq, (P_FIELD + 1) // 4, P_FIELD)
        if pow(y, 2, P_FIELD) != y_sq:
            raise InputError("public key point is not on secp256k1")
        if (y & 1) != (raw[0] & 1):
            y = P_FIELD - y
        return x, y
    if len(raw) == 65 and raw[0] == 4:
        x = int.from_bytes(raw[1:33], "big")
        y = int.from_bytes(raw[33:], "big")
        if x >= P_FIELD or y >= P_FIELD:
            raise InputError("public key coordinate out of range")
        if (y * y - (pow(x, 3, P_FIELD) + 7)) % P_FIELD != 0:
            raise InputError("public key point is not on secp256k1")
        return x, y
    raise InputError("public_key must be 33-byte compressed (02/03...) or "
                     "65-byte uncompressed (04...) hex")


def _scalar(text, name):
    raw = parse_hex(text, name, 32)
    v = int.from_bytes(raw, "big")
    if not 1 <= v < N_ORDER:
        raise InputError(f"{name} must be in [1, n-1]")
    return v


def verify_ecdsa(public_key_hex, msg_hash_hex, r_hex, s_hex):
    """Verify an ECDSA signature. Verify-only: no signing path exists."""
    q = parse_public_key(public_key_hex)
    z = int.from_bytes(parse_hex(msg_hash_hex, "msg_hash", 32), "big")
    r = _scalar(r_hex, "r")
    s = _scalar(s_hex, "s")
    w = pow(s, -1, N_ORDER)
    point = _add(_mul(z * w % N_ORDER, G_POINT), _mul(r * w % N_ORDER, q))
    valid = point is not None and point[0] % N_ORDER == r
    return {
        "valid": valid,
        "curve": "secp256k1",
        "verify_only": True, "signed": False,
        "s_malleability": {
            "s_is_high": s > N_ORDER // 2,
            "low_s_rule_bip146": s <= N_ORDER // 2,
            "note": ("(r, n-s) verifies for the same message/key; high-s "
                     "is valid ECDSA but malleable -- most chains "
                     "(BIP146) require low-s")},
        "note": ("Verification over supplied values only. A valid "
                 "signature proves the holder of the matching private "
                 "key signed this hash; it does not identify a person."),
    }


def public_key_fingerprint(public_key_hex):
    """SHA-256 fingerprint of the compressed public key encoding."""
    x, y = parse_public_key(public_key_hex)
    compressed = bytes([2 | (y & 1)]) + x.to_bytes(32, "big")
    return {
        "compressed_hex": compressed.hex(),
        "uncompressed_hex": (b"\x04" + x.to_bytes(32, "big")
                             + y.to_bytes(32, "big")).hex(),
        "fingerprint_sha256_hex": hashlib.sha256(compressed).hexdigest(),
        "x_hex": format(x, "064x"), "y_hex": format(y, "064x"),
        "note": ("Fingerprint of the public key only. Public keys are "
                 "safe to share; private keys/seeds must never enter "
                 "this agent."),
    }
