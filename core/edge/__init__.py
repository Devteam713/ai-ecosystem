"""Sentenial-X Edge observer node (SX-08).

A lightweight event forwarder: an Edge node observes Core-shaped events,
wraps them in a versioned, authenticated envelope, queues them in a
bounded local outbox, and forwards them to a Core receiver. All
forwarded content is metadata-only under the same redaction as SX-01.

Stdlib only. See docs/edge-sx08.md for the full design.
"""

from core.edge.canonical import canonical_json
from core.edge.envelope import build_envelope
from core.edge.forwarder import EdgeForwarder, backoff_for
from core.edge.identity import (
    AuthError,
    load_core_keys,
    load_node_key,
    sign_envelope,
    validate_node_id,
    verify_request,
)
from core.edge.outbox import Outbox
from core.edge.receiver import CoreReceiver

__all__ = [
    "AuthError",
    "CoreReceiver",
    "EdgeForwarder",
    "Outbox",
    "backoff_for",
    "build_envelope",
    "canonical_json",
    "load_core_keys",
    "load_node_key",
    "sign_envelope",
    "validate_node_id",
    "verify_request",
]
