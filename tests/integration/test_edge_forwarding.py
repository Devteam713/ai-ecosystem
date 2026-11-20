"""Edge forwarding integration tests (SX-08).

All tests run against a real in-process Core receiver on a loopback
ephemeral port — no external destination is ever contacted. Keys
used here are test-only strings, never real credentials.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(
    0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
)

from core.edge.canonical import canonical_json  # noqa: E402
from core.edge.envelope import build_envelope  # noqa: E402
from core.edge.forwarder import EdgeForwarder, backoff_for  # noqa: E402
from core.edge.identity import auth_headers  # noqa: E402
from core.edge.outbox import Outbox  # noqa: E402
from core.edge.receiver import CoreReceiver  # noqa: E402

NODE = "edge-test-node"
KEY = "test-only-key-do-not-use"
WRONG_KEY = "test-only-wrong-key"


def _event(event_id="evt-1", **metadata):
    return {
        "event_id": event_id,
        "task_id": "task-1",
        "event_type": "submitted",
        "timestamp": time.time(),
        "metadata": metadata,
    }


class EdgeTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.outbox = Outbox(os.path.join(self.tmp.name, "outbox.jsonl"))
        self.receiver = CoreReceiver(
            {NODE: KEY}, os.path.join(self.tmp.name, "received.jsonl")
        )
        self.sleeps: list = []
        self.forwarder = EdgeForwarder(
            self.outbox, NODE, KEY, self.receiver.url, sleep=self.sleeps.append
        )

    def tearDown(self):
        self.receiver.stop()
        self.tmp.cleanup()

    def test_delivery_metadata_only(self):
        """Proof 1: delivery works, and content keys never arrive."""
        self.forwarder.observe(
            _event(prompt="secret-text", content="more-secret", error_code="adapter_x")
        )
        summary = self.forwarder.flush()
        self.assertEqual(summary["delivered"], 1)
        self.assertEqual(summary["remaining"], 0)
        received = self.receiver.received()
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["event"]["event_id"], "evt-1")
        self.assertEqual(received[0]["node_id"], NODE)
        self.assertNotIn("prompt", received[0]["event"]["metadata"])
        self.assertNotIn("content", received[0]["event"]["metadata"])
        self.assertEqual(received[0]["event"]["metadata"]["error_code"], "adapter_x")
        blob = json.dumps(received)
        self.assertNotIn("secret-text", blob)
        self.assertNotIn("more-secret", blob)

    def test_retry_after_outage(self):
        """Proof 2: outage keeps the envelope; recovery delivers it."""
        self.receiver.stop()
        self.forwarder.observe(_event())
        summary = self.forwarder.flush()
        self.assertEqual(summary["delivered"], 0)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(len(self.outbox.pending()), 1)
        self.assertEqual(self.sleeps, [1.0])  # backoff after first failure
        self.receiver = CoreReceiver(
            {NODE: KEY}, os.path.join(self.tmp.name, "received.jsonl")
        )
        self.forwarder.core_url = self.receiver.url
        summary = self.forwarder.flush()
        self.assertEqual(summary["delivered"], 1)
        self.assertEqual(len(self.receiver.received()), 1)

    def test_bad_credentials_rejected_and_dead_lettered(self):
        """Proof 3: a wrong key gets 401, no retry, receiver stays empty."""
        bad = EdgeForwarder(
            self.outbox, NODE, WRONG_KEY, self.receiver.url, sleep=lambda s: None
        )
        bad.observe(_event())
        summary = bad.flush()
        self.assertEqual(summary["auth_rejected"], 1)
        self.assertEqual(len(self.outbox.pending()), 0)
        self.assertEqual(self.receiver.received(), [])
        dead = self.outbox.dead_letters()
        self.assertEqual(len(dead), 1)
        self.assertEqual(dead[0]["reason"], "auth_rejected")

    def test_tampered_body_rejected(self):
        envelope = build_envelope(_event(), NODE)
        body = bytearray(canonical_json(envelope))
        body[-3:-2] = b"X"  # tamper inside the payload
        headers = auth_headers(NODE, envelope, KEY)
        request = urllib.request.Request(
            self.receiver.url + "/edge/events",
            data=bytes(body),
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(ctx.exception.code, 401)
        self.assertEqual(self.receiver.received(), [])

    def test_stale_timestamp_rejected(self):
        envelope = build_envelope(_event(), NODE)
        headers = auth_headers(NODE, envelope, KEY, timestamp=time.time() - 3600)
        request = urllib.request.Request(
            self.receiver.url + "/edge/events",
            data=canonical_json(envelope),
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(ctx.exception.code, 401)

    def test_bounded_outbox_drops_oldest(self):
        small = Outbox(os.path.join(self.tmp.name, "small.jsonl"), max_entries=3)
        for index in range(5):
            small.enqueue(build_envelope(_event(f"evt-{index}"), NODE))
        pending = small.pending_envelopes()
        self.assertEqual([e["event"]["event_id"] for e in pending], ["evt-2", "evt-3", "evt-4"])
        self.assertEqual(small.counters()["dropped"], 2)
        self.assertEqual(small.counters()["enqueued"], 5)

    def test_backoff_schedule(self):
        self.assertEqual(backoff_for(0), 1.0)
        self.assertEqual(backoff_for(1), 2.0)
        self.assertEqual(backoff_for(2), 4.0)
        self.assertEqual(backoff_for(10), 60.0)  # capped

    def test_max_attempts_dead_letters(self):
        self.receiver.stop()
        quiet = EdgeForwarder(
            self.outbox, NODE, KEY, self.receiver.url, sleep=lambda s: None
        )
        quiet.outbox = Outbox(
            os.path.join(self.tmp.name, "short.jsonl"), max_attempts=2
        )
        quiet.observe(_event())
        quiet.flush()
        self.assertEqual(len(quiet.outbox.pending()), 1)
        quiet.flush()
        self.assertEqual(len(quiet.outbox.pending()), 0)
        dead = quiet.outbox.dead_letters()
        self.assertEqual(len(dead), 1)
        self.assertEqual(dead[0]["reason"], "max_attempts")

    def test_alethia_summary_forwarded_rule_codes_only(self):
        self.forwarder.observe(
            _event(),
            alethia={
                "decision": "flag_for_review",
                "trust_score": 0.4,
                "entropy_band": "high",
                "reasons": ["coherence_low"],
                "content": "must-not-arrive",
            },
        )
        self.forwarder.flush()
        received = self.receiver.received()
        self.assertEqual(received[0]["alethia"]["decision"], "flag_for_review")
        self.assertEqual(received[0]["alethia"]["reasons"], ["coherence_low"])
        self.assertNotIn("content", received[0]["alethia"])


if __name__ == "__main__":
    unittest.main()
