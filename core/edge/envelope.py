"""Forwarded-event envelope, schema ``edge/forwarded-event/1.0``.

Built on the stable SX-01 event shape (``core/events/events.py``):
an envelope carries one Core event plus an optional Alethia decision
summary (SX-02: decision, trust score, entropy band, reason codes
only). Everything passes through ``core/store/store.py``'s sanitize
step, so content-bearing keys are stripped defensively — a forwarded
envelope is metadata-only even if a caller passes content by mistake.
"""

from __future__ import annotations

import time
import uuid

from core.edge.canonical import canonical_json  # noqa: F401  (re-exported)
from core.edge.identity import validate_node_id
from core.events.events import EVENT_TYPES
from core.store.store import sanitize

SCHEMA_VERSION = "edge/forwarded-event/1.0"

_EVENT_FIELDS = ("event_id", "task_id", "event_type", "timestamp", "metadata")


def build_envelope(event: dict, node_id: str, alethia: dict | None = None) -> dict:
    """Wrap one Core event in a signed-ready envelope (signing is separate).

    Raises ValueError on a bad node id, a missing event field, or an
    unknown event type. The event's metadata is sanitized; the Alethia
    summary, when present, keeps only decision/trust/band/reasons.
    """
    validate_node_id(node_id)
    if not isinstance(event, dict):
        raise ValueError("event must be a dict")
    for field_name in _EVENT_FIELDS:
        if field_name not in event:
            raise ValueError(f"event missing field {field_name!r}")
    if event["event_type"] not in EVENT_TYPES:
        raise ValueError(f"unknown event type {event['event_type']!r}")
    if not isinstance(event["metadata"], dict):
        raise ValueError("event metadata must be a dict")

    envelope: dict = {
        "schema_version": SCHEMA_VERSION,
        "envelope_id": uuid.uuid4().hex,
        "node_id": node_id,
        "sent_at": time.time(),
        "event": {
            "event_id": event["event_id"],
            "task_id": event["task_id"],
            "event_type": event["event_type"],
            "timestamp": event["timestamp"],
            "metadata": sanitize(event["metadata"]),
        },
    }
    if alethia is not None:
        if not isinstance(alethia, dict):
            raise ValueError("alethia summary must be a dict")
        envelope["alethia"] = sanitize(
            {
                key: alethia[key]
                for key in ("decision", "trust_score", "entropy_band", "reasons")
                if key in alethia
            }
        )
    return envelope


def validate_envelope(envelope: dict) -> None:
    """Validate a received envelope's shape. Raises ValueError on any problem."""
    if not isinstance(envelope, dict):
        raise ValueError("envelope must be a dict")
    if envelope.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"unsupported schema version {envelope.get('schema_version')!r}")
    for field_name in ("envelope_id", "node_id", "sent_at", "event"):
        if field_name not in envelope:
            raise ValueError(f"envelope missing field {field_name!r}")
    validate_node_id(envelope["node_id"])
    event = envelope["event"]
    if not isinstance(event, dict):
        raise ValueError("envelope event must be a dict")
    for field_name in _EVENT_FIELDS:
        if field_name not in event:
            raise ValueError(f"event missing field {field_name!r}")
    if event["event_type"] not in EVENT_TYPES:
        raise ValueError(f"unknown event type {event['event_type']!r}")
    if not isinstance(event["metadata"], dict):
        raise ValueError("event metadata must be a dict")
    if "alethia" in envelope and not isinstance(envelope["alethia"], dict):
        raise ValueError("alethia summary must be a dict")
