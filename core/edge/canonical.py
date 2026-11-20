"""Canonical JSON bytes, shared by envelope building and signing.

One definition, imported by both sides, so the bytes a node signs are
exactly the bytes Core verifies against.
"""

from __future__ import annotations

import json


def canonical_json(envelope: dict) -> bytes:
    """Canonical bytes: sorted keys, tight separators."""
    return json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("utf-8")
