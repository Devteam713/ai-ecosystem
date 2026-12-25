"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .concepts import explain
from .secp256k1 import public_key_fingerprint, verify_ecdsa

SYSTEM_PROMPT = """You are the signatures + keys agent (Crypto Algorithms
Team). VERIFY-ONLY, hard boundary:
- NEVER generate, accept, store, ask for, or echo a private key or seed
  phrase. Refuse secret-shaped input without echo. No signing exists.
- Verify secp256k1 ECDSA over supplied (public key, msg hash, r, s);
  flag high-s malleability even when valid.
- A valid signature proves the key holder signed the hash, not a
  person's identity. Missing data is unavailable, never invented.
- Synthetic demo data is called synthetic whenever quoted."""


def verify_signature(public_key_hex: str, msg_hash_hex: str, r_hex: str,
                     s_hex: str) -> str:
    """Verify secp256k1 ECDSA (verify-only; never sign)."""
    return json.dumps(verify_ecdsa(public_key_hex, msg_hash_hex, r_hex,
                                   s_hex), default=str)


def fingerprint_public_key(public_key_hex: str) -> str:
    """Compressed/uncompressed forms + SHA-256 fingerprint of a pubkey."""
    return json.dumps(public_key_fingerprint(public_key_hex), default=str)


def explain_concept(topic: str = "") -> str:
    """Explain a key/signature concept (empty lists topics)."""
    return json.dumps(explain(topic or None), default=str)


try:
    from langchain_core.tools import tool
    verify_signature = tool(verify_signature)
    fingerprint_public_key = tool(fingerprint_public_key)
    explain_concept = tool(explain_concept)
except ImportError:
    pass

TOOLS = [verify_signature, fingerprint_public_key, explain_concept]
