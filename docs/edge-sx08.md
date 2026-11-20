# SX-08 — Sentenial-X Edge observer node

**Status:** Implemented as a forwarding demo against a local loopback
receiver (this repo, unpushed). **Stack:** Python 3.12, stdlib only.
**Code:** `core/edge/` (`envelope.py`, `identity.py`, `outbox.py`,
`forwarder.py`, `receiver.py`, `canonical.py`).
**Tests:** `tests/integration/test_edge_forwarding.py` (9 tests).
**Demo:** `~/workspace/sx08-proof-run/sx08_proof.py` (3 proofs, real
loopback receiver, artifacts under `artifacts/`).

## What this is — and is not

An Edge node observes Core-shaped events and forwards them to Core.
It is a **forwarding demo against a test receiver**, not a deployed
Edge fleet and not a production identity system. Real deployment, key
distribution, fleet management, and transport security remain future
work (see "Left open" below).

## Event schema — `edge/forwarded-event/1.0`

Built on the stable SX-01 event shape (`core/events/events.py`):

```json
{
  "schema_version": "edge/forwarded-event/1.0",
  "envelope_id": "<uuid hex>",
  "node_id": "edge-node-01",
  "sent_at": 1793070928.33,
  "event": {
    "event_id": "<uuid hex>",
    "task_id": "task-1",
    "event_type": "completed",
    "timestamp": 1793070928.33,
    "metadata": { "error_code": "ok" }
  },
  "alethia": {
    "decision": "allow",
    "trust_score": 1.0,
    "entropy_band": "normal",
    "reasons": []
  }
}
```

- `event_type` must be one of the SX-01 lifecycle types; anything
  else is rejected at build time and at intake.
- `alethia` is optional and carries the SX-02 decision summary only:
  decision, trust score, entropy band, reason codes. Never content.
- Envelopes are signed over canonical JSON (sorted keys, tight
  separators), so the bytes a node signs are exactly the bytes Core
  verifies.

## Node identity binding

A node is identified by two things together, never one alone:

1. A stable, operator-assigned `node_id` (1–64 chars, alphanumerics
   plus `.` `_` `-`), sent in the `X-Edge-Node` header.
2. An HMAC-SHA256 signature over the canonical envelope bytes, sent
   in `X-Edge-Signature`, with `X-Edge-Timestamp` for freshness.

The node id alone proves nothing — Core accepts a node only when
the signature verifies against a key Core holds for that exact id.

## Authentication

Keys come from environment variables ONLY — never hardcoded, never
committed:

- Node side: `SENTENIAL_EDGE_NODE_KEY` — this node's single secret.
- Core side: `SENTENIAL_EDGE_NODE_KEYS` — `node_id:key` pairs,
  comma-separated, one per authorized node. Malformed entries raise
  instead of being silently skipped, so a half-loaded keyring never
  looks like an empty one.

Verification is constant-time (`hmac.compare_digest`) and rejects,
with HTTP 401: unknown nodes, missing signatures, malformed or
stale timestamps (replay window: 300 seconds), and bad signatures.
Auth failures are permanent for that envelope — the forwarder
dead-letters them and stops the flush, so a bad key never hammers
Core with retries.

## Retry and backpressure

- `observe` never touches the network: events are enveloped and
  appended to a local JSONL outbox, so observing keeps working
  while Core is down.
- `flush` posts pending envelopes in order. Transient failures
  (connection errors, 429, 5xx) keep the envelope for retry with
  exponential backoff: 1s, 2s, 4s, … capped at 60s.
- The outbox is BOUNDED (`max_entries`, default 1000). When it
  fills, the oldest envelopes are dropped first and counted —
  the queue never grows without limit, no matter how long Core is
  unreachable.
- After `max_attempts` (default 5) transient failures, an envelope
  moves to a dead-letter file for operator review. It is never
  silently discarded.
- Counters (`enqueued`, `delivered`, `dropped`, `dead_lettered`,
  `auth_rejected`) persist in a sidecar JSON file, so loss is
  visible, not just success.

Long-outage policy, stated plainly: the node keeps observing into
a bounded queue, drops oldest first when full, and dead-letters
after repeated failures. An Edge node is an observer, not a store
of record — Core is the system of record, and an Edge node that
cannot reach Core for a long time loses its oldest observations
by design rather than crashing or growing forever.

## Privacy boundaries

Forwarded events are metadata-only under the same redaction as
SX-01 (`core/store/store.py::sanitize`): content-bearing keys
(`messages`, `prompt`, `content`, `output`, `response`, `text`)
are stripped at envelope build time AND again at receiver intake
(defense in depth). Alethia summaries carry rule codes only, never
text. The receiver stores nothing but accepted envelopes. No
payload content and no secret ever crosses the Edge boundary — the
proof run asserts this by planting content keys and confirming
their absence from every stored file.

## Receiver

`core.edge.receiver.CoreReceiver` is the Core-side component: a
stdlib `ThreadingHTTPServer` accepting `POST /edge/events` only.
It verifies auth before parsing, validates envelope shape (400 on
bad shape), re-sanitizes, and appends accepted envelopes to a
received JSONL log. It binds 127.0.0.1 by default. A standalone
form exists (`python3 -m core.edge.receiver`, keys from the
environment). Exposing it beyond localhost is a deployment
decision that needs real transport security first.

## Controlled demo results (real loopback runs)

1. **Delivery:** observed event arrives at Core; metadata-only;
   content keys stripped (proof + unit test).
2. **Retry after outage:** flush while Core is down keeps the
   envelope (backoff 1s recorded); flush after recovery delivers
   it (proof + unit test).
3. **Bad credentials:** wrong key gets 401, is dead-lettered
   without retry, and Core receives nothing (proof + unit test).

Also covered by tests: tampered body → 401, stale timestamp →
401, bounded outbox drops oldest first, max-attempts dead-letter,
backoff schedule (1/2/4/…/60 capped), Alethia summary forwarding
with rule codes only.

## Left open (future work, not claimed here)

- A deployed Edge fleet: provisioning, key distribution and
  rotation, node revocation, fleet health monitoring.
- Transport security for non-localhost deployment (TLS, and
  mTLS as the natural upgrade from shared-secret HMAC).
- A production identity system (per-node key issuance, expiry).
- Core-side ingestion from the received log into the SX-01
  event/telemetry stores (the receiver log is currently its own
  file; merging it into Core's stores is a small, explicit step).
- Live-network validation: everything here ran against a
  loopback receiver on one machine.
