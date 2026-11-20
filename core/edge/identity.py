"""Node identity binding and request authentication (SX-08).

Identity: a node proves who it is with a stable, operator-assigned
``node_id`` plus an HMAC-SHA256 signature over the canonical envelope
bytes. Keys come from environment variables ONLY — never hardcoded,
never committed:

- Node side: ``SENTENIAL_EDGE_NODE_KEY`` — this node's single secret.
- Core side: ``SENTENIAL_EDGE_NODE_KEYS`` — ``node_id:key`` pairs,
  comma-separated, one per authorized node.

Verification is constant-time (``hmac.compare_digest``), rejects
unknown nodes, bad signatures, and timestamps older than
``MAX_SKEW_SECONDS`` (replay window). Auth failures are permanent
for that envelope: the forwarder dead-letters them instead of
retrying, so a bad key never hammers Core.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import time

from core.edge.canonical import canonical_json

NODE_KEY_ENV = "SENTENIAL_EDGE_NODE_KEY"
CORE_KEYS_ENV = "SENTENIAL_EDGE_NODE_KEYS"
MAX_SKEW_SECONDS = 300

_NODE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class AuthError(ValueError):
    """Raised when a node's identity or signature does not verify."""


def validate_node_id(node_id: str) -> None:
    if not isinstance(node_id, str) or not _NODE_ID_RE.match(node_id):
        raise ValueError(
            f"invalid node_id {node_id!r}: 1-64 chars, alphanumerics plus . _ -"
        )


def load_node_key() -> str:
    """This node's secret, from the environment only."""
    key = os.environ.get(NODE_KEY_ENV, "").strip()
    if not key:
        raise AuthError(f"{NODE_KEY_ENV} is not set; refusing to sign unsigned")
    return key


def load_core_keys() -> dict[str, str]:
    """Authorized node keys for Core, from the environment only.

    Format: ``node-a:key-a,node-b:key-b``. Malformed entries raise
    rather than being silently skipped — a half-loaded keyring must
    never look like an empty one.
    """
    raw = os.environ.get(CORE_KEYS_ENV, "").strip()
    if not raw:
        raise AuthError(f"{CORE_KEYS_ENV} is not set; refusing to verify against nothing")
    keys: dict[str, str] = {}
    for pair in raw.split(","):
        pair = pair.strip()
        if not pair or ":" not in pair:
            raise AuthError(f"malformed entry in {CORE_KEYS_ENV}: {pair!r}")
        node_id, key = pair.split(":", 1)
        node_id, key = node_id.strip(), key.strip()
        validate_node_id(node_id)
        if not key:
            raise AuthError(f"empty key for node {node_id!r} in {CORE_KEYS_ENV}")
        keys[node_id] = key
    return keys


def sign_envelope(envelope: dict, key: str) -> str:
    """Hex HMAC-SHA256 over the canonical envelope bytes."""
    return hmac.new(key.encode("utf-8"), canonical_json(envelope), hashlib.sha256).hexdigest()


def auth_headers(node_id: str, envelope: dict, key: str, timestamp: float | None = None) -> dict:
    """Headers a forwarder sends with an envelope."""
    validate_node_id(node_id)
    return {
        "X-Edge-Node": node_id,
        "X-Edge-Signature": sign_envelope(envelope, key),
        "X-Edge-Timestamp": str(timestamp if timestamp is not None else time.time()),
    }


def verify_request(
    node_id: str | None,
    timestamp: str | None,
    signature: str | None,
    body: bytes,
    keys: dict[str, str],
    now: float | None = None,
) -> None:
    """Verify one received request. Raises AuthError on any failure."""
    if not node_id or node_id not in keys:
        raise AuthError(f"unknown node {node_id!r}")
    if not signature:
        raise AuthError("missing signature")
    try:
        sent_at = float(timestamp) if timestamp is not None else 0.0
    except (TypeError, ValueError):
        raise AuthError("malformed timestamp")
    current = time.time() if now is None else now
    if abs(current - sent_at) > MAX_SKEW_SECONDS:
        raise AuthError("stale timestamp (replay window exceeded)")
    expected = hmac.new(keys[node_id].encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise AuthError("bad signature")
