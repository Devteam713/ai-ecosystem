"""Key/signature concepts explainer. Educational, verify-only framing."""
from __future__ import annotations

from .guard import InputError, reject_secret_shaped

CONCEPTS = {
    "private-key": {
        "summary": "A secret 256-bit number. Whoever holds it controls "
                   "the funds/identity. It must never be typed into "
                   "agents, websites, or chats -- including this one.",
        "this_agent": "Refuses private-key-shaped input without echo; "
                      "no generation, storage, or signing."},
    "public-key": {
        "summary": "Curve point Q = d*G derived from the private key d. "
                   "Safe to share; signatures verify against it.",
        "this_agent": "Parses compressed/uncompressed secp256k1 public "
                      "keys, fingerprints them, verifies against them."},
    "seed-phrase": {
        "summary": "BIP39 mnemonic encoding wallet entropy; derives "
                   "many keys (BIP32/44). Equivalent to all the private "
                   "keys it can derive.",
        "this_agent": "Refuses seed-phrase-shaped input without echo."},
    "ecdsa": {
        "summary": "Elliptic Curve Digital Signature Algorithm. "
                   "Signature (r, s) over a message hash; verification "
                   "recomputes a curve point from (z, r, s, Q).",
        "this_agent": "Verify-only secp256k1 ECDSA, pure Python."},
    "s-malleability": {
        "summary": "For any valid (r, s), (r, n-s) is also valid. "
                   "Chains require low-s (s <= n/2, BIP146) so a "
                   "signature cannot be mutated in transit.",
        "this_agent": "Flags high-s even when the signature verifies."},
    "schnorr": {
        "summary": "Linear signature scheme (BIP340 on secp256k1 for "
                   "Bitcoin Taproot). Simpler proofs, native key/"
                   "signature aggregation (MuSig).",
        "this_agent": "Explained only; verification here is ECDSA."},
    "ed25519": {
        "summary": "EdDSA over Curve25519 (Solana, SSH, Signal). "
                   "Deterministic nonces, fast, cofactor pitfalls in "
                   "some verification variants.",
        "this_agent": "Explained only; not implemented here."},
    "nonce-reuse": {
        "summary": "Reusing the ECDSA nonce k across two signatures "
                   "leaks the private key algebraically. RFC6979 "
                   "deterministic nonces prevent accidental reuse.",
        "this_agent": "Explained as a warning; no signing, so no "
                      "nonce handling here."},
    "message-hash": {
        "summary": "Signatures sign a fixed-size hash of the message, "
                   "not the message. Which hash, and any domain "
                   "separation/prefix, is part of the protocol.",
        "this_agent": "Takes the 32-byte hash as supplied; hashing "
                      "policy belongs to the caller/protocol."},
}


def explain(topic=None):
    if topic is None:
        return {"topics": sorted(CONCEPTS),
                "note": "Supply a topic for the full explainer."}
    reject_secret_shaped(topic, "topic")
    key = topic.strip().lower().replace("_", "-").replace(" ", "-")
    if key not in CONCEPTS:
        raise InputError(f"unknown topic; available: "
                         f"{', '.join(sorted(CONCEPTS))}")
    return {"topic": key, **CONCEPTS[key],
            "verify_only": True,
            "note": "Educational summary, not a security audit."}
