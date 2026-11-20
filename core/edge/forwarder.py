"""Edge forwarder: observe -> enqueue -> flush to Core (SX-08).

``observe`` wraps a Core event in an envelope and stores it in the
bounded outbox; it never touches the network, so observing keeps
working while Core is down. ``flush`` posts each pending envelope
in order to ``<core_url>/edge/events`` with HMAC auth headers:

- 2xx: delivered, removed from the outbox.
- 401: auth rejected — dead-lettered immediately and the flush stops,
  so a bad key never hammers Core.
- 429 / 5xx / connection error: transient — kept for retry with
  exponential backoff (``backoff_for``), dead-lettered after
  ``max_attempts`` attempts.

Backoff is a pure function and the sleep is injectable, so tests
can assert pacing without waiting.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request

from core.edge.canonical import canonical_json
from core.edge.envelope import build_envelope
from core.edge.identity import auth_headers
from core.edge.outbox import Outbox


def backoff_for(attempts: int, base: float = 1.0, cap: float = 60.0) -> float:
    """Exponential backoff seconds after ``attempts`` failures."""
    if attempts < 0:
        raise ValueError("attempts must be >= 0")
    return min(cap, base * (2**attempts))


class EdgeForwarder:
    """Queues observed events locally and forwards them to Core."""

    def __init__(
        self,
        outbox: Outbox,
        node_id: str,
        node_key: str,
        core_url: str,
        timeout: float = 10.0,
        sleep=time.sleep,
    ) -> None:
        self.outbox = outbox
        self.node_id = node_id
        self.node_key = node_key
        self.core_url = core_url.rstrip("/")
        self.timeout = timeout
        self.sleep = sleep

    def observe(self, event: dict, alethia: dict | None = None) -> str:
        """Envelope an event and enqueue it. Returns the envelope id."""
        return self.outbox.enqueue(build_envelope(event, self.node_id, alethia))

    def _post(self, envelope: dict) -> int:
        body = canonical_json(envelope)
        headers = auth_headers(self.node_id, envelope, self.node_key)
        request = urllib.request.Request(
            self.core_url + "/edge/events",
            data=body,
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                response.read()
                return response.status
        except urllib.error.HTTPError as exc:
            return exc.code
        except urllib.error.URLError:
            return 0  # unreachable: transient, keep for retry

    def flush(self) -> dict:
        """Attempt every pending envelope once, in order."""
        summary = {"delivered": 0, "failed": 0, "auth_rejected": 0, "remaining": 0}
        for record in self.outbox.pending():
            envelope = record["envelope"]
            envelope_id = envelope["envelope_id"]
            status = self._post(envelope)
            if 200 <= status < 300:
                self.outbox.mark_delivered(envelope_id)
                summary["delivered"] += 1
            elif status == 401:
                self.outbox.mark_auth_rejected(envelope_id)
                summary["auth_rejected"] += 1
                break  # bad credentials will not fix themselves; stop here
            else:
                outcome = self.outbox.mark_failed(envelope_id)
                summary["failed"] += 1
                if outcome == "kept":
                    self.sleep(backoff_for(record["attempts"]))
        summary["remaining"] = len(self.outbox.pending())
        return summary
