# Sentenial-X Roadmap — Corrected to Verified State

**Repo:** `Devteam713/ai-ecosystem` · **Tree:** local only, unpushed · **Tests:** 233 passing (SX-01–SX-08 scope, verified 2026-10-27)
**Stack:** Python 3.12, standard library only, zero third-party packages
**Corrected:** 2026-10-26, from inspection and test runs — not from the older
Airtable snapshot. (Airtable itself is not updated from here; treat this file
as the corrected record.) **Refreshed:** 2026-10-29 to the final verified
state: all eight items Implemented, 233 tests green for the SX scope. (The
tree's full suite is now 316 including the later cyber-agent fold-in, a
separate thread.)

## Status at a glance

| ID | Feature | Status | Priority |
|----|---------|--------|----------|
| SX-01 | Live telemetry and evidence pipeline | Implemented — live proof run still to do | P0 |
| SX-02 | Alethia semantic survivability | Implemented — proof run passed, unpushed | P0 |
| SX-03 | Prometheus and Grafana monitoring | Implemented — live-stack evaluation pending | P1 |
| SX-04 | Automated testing and security gates | Implemented — adversarial depth is SX-05 | P1 |
| SX-05 | X-Vector Pro adversarial validation | Implemented — proof run passed, unpushed | P1 |
| SX-06 | Live dashboard (stdlib server, not FastAPI/React) | Implemented | P1 |
| SX-07 | Docker and deployment hardening | Implemented — proof run passed, container build/run pending real infra, unpushed | P1 |
| SX-08 | Sentenial-X Edge observer node | Implemented — demo vs loopback receiver, unpushed | P2 |

## SX-01 — Live telemetry and evidence pipeline (P0): Implemented

**Evidence (verified in the repo):**

- Persistent shared stores (`core/store/store.py`): task, workflow, event, and
  telemetry stores backed by atomic JSON writes and JSONL appends.
- The API persists task metadata always, and content only when
  `persist_content` is true; otherwise it is redacted.
- Events and telemetry are metadata-only — never prompt or response content.
- The dashboard reads the live store and its approve/reject actions resume
  through the orchestrator's gates and save state back.

**Still to do (the Step 1 proof run):** submit a real event, verify it
persists, retrieve it through the API, and correlate its lifecycle, routing
metadata, timing, and outcome. A full live-backend event still needs a
reachable backend (local Ollama or an API key in the environment).

## SX-02 — Alethia semantic survivability (P0): Implemented

**Evidence (verified in the repo, 2026-10-26):**

- New stdlib-only package `core/alethia/`: `entropy.py` (Shannon
  bits/char + bits/token, repetition, wordlikeness, band labels),
  `trust.py` (versioned trust vector: screen/entropy/coherence scores,
  overall = minimum), `decision.py` (versioned policy: block /
  flag_for_review / allow), `assess.py` (versioned assessment assembly).
  Full schema + rules + limits documented in `docs/alethia-sx02.md`.
- Wired into the Core pipeline, not a standalone script:
  `GatewayService.infer` assesses every request after the heuristic
  screen; a `block` raises `GatewayError("alethia_blocked")` before
  routing (nothing routed, executed, or sent anywhere); a
  `flag_for_review` runs but TaskAPI holds the result as
  `awaiting_review` for human release/reject; an `allow` runs normally.
- Evidence flows through the SX-01 stores, correlated by request/task
  id: a `policy_decision` telemetry event on every request, `flagged`
  events carrying Alethia scores, and the full assessment in the
  redacted task record (metadata only — no input content anywhere).
- Deterministic: same input yields the identical assessment, pinned by
  golden values in `tests/unit/test_alethia.py` and proven across two
  separate processes in the proof run.
- Authorized vs adversarial, proven live (`~/workspace/sx02-proof-run/`):
  benign prose completes (`allow`, trust 1.0); prompt-injection phrasing
  is held (`flag_for_review`, trust 0.4, released by a reviewer in the
  proof); secret-exfiltration phrasing is blocked pre-routing
  (`alethia_blocked`, zero routed events for it); an encoded blob is
  held (`high` band + `coherence_low`, trust 0.0). Fresh-API retrieval
  from disk verified; canary + input text absent from all stores.
- **Still open:** the telemetry `routed` event still records
  `deployment_id` as null (routing is recorded before scheduler
  deployment selection). SX-02 correlates by task/request id, so it did
  not need the fix; deployment-level routing attribution remains open.
- **Honest limits:** heuristic shape statistics, not a detector —
  bands and reasons have false positives/negatives; the block set is
  deliberately narrow (credential exfiltration only) so legitimate
  security discussion is flagged, not blocked; flagged tasks still run
  the model call and are held at the result, so a reviewer must act.

## SX-03 — Prometheus and Grafana monitoring (P1): Implemented

**Evidence (verified in the repo, 2026-10-26):**

- New stdlib-only package `core/metrics/`: `collector.py`
  (aggregates `telemetry.jsonl`, `events.jsonl`, `tasks.json` fresh
  on every scrape — no caching, no hardcoded values), `exposition.py`
  (hand-rolled Prometheus text format; no client library, keeping the
  zero-dependency rule), `alerts.py` (evaluator mirroring the shipped
  PromQL thresholds).
- Endpoint: `GET /metrics` on the live dashboard server
  (`apps/dashboard/server.py`, same `127.0.0.1` bind), serving at
  minimum request counts, policy decisions by decision, entropy band
  counts, a trust-score histogram, flagged/blocked counts, and error
  counts by code — plus screened reasons, task events, held-task
  gauge, and duration count/sum.
- Grafana dashboard `deploy/grafana/sentenial-x-dashboard.json`
  built on exactly those metric names; Prometheus rules
  `deploy/prometheus/alerts.yaml` for block-rate, high-band, low-trust,
  and error-rate breaches (each with a 5-observation minimum sample
  and `for: 5m`); a unit test pins the shipped YAML expressions to
  the evaluator's, so they cannot drift.
- Proof run passed (`~/workspace/sx03-proof-run/`, real TaskAPI →
  GatewayService → local test backend): empty store renders zeros;
  5 real requests move every key metric (allow 2, flag 2, block 1,
  high band 1, flagged 2, held 1, errors `alethia_blocked` 1 +
  `max_attempts_exceeded` 1); a controlled breach (6 blocked + 5
  high-band) fires all four alert conditions against live values
  (block 0.438 > 0.2, high-band 0.375 > 0.3, low-trust 0.875 > 0.4,
  error 0.500 > 0.1). Full details in `docs/monitoring-sx03.md`.
- **Tests:** 204 passing (was 193; 11 new SX-03 tests).

**Still open:** evaluation against a real Prometheus/Grafana stack —
containers cannot start in this VM, so no live server has fired
these rules or rendered this dashboard yet. The stdlib evaluator
proves the threshold logic, not the `for: 5m` hold period, and
nothing here simulates a Prometheus or Grafana server.

## SX-04 — Automated testing and security gates (P1): Implemented

**Evidence (verified 2026-10-26):**

- 204 tests passing, full suite run locally
  (`python3 -m unittest discover -s tests -t .`, ~67s, OK). All five
  suite families exist and run under that one command: unit
  (`tests/unit/`), gateway (`tests/gateway/`), integration
  (`tests/integration/`), end-to-end (`tests/end_to_end/`), adversarial
  (`tests/adversarial/`, rejection-only depth — real adversarial
  validation is SX-05's job).
- Dependency gate ADDED: `tools/import_scan.py` (stdlib only) proves
  zero third-party imports across all 116 Python files, matching
  `pyproject.toml` (`dependencies = []`). Proven both ways: clean PASS,
  and FAIL (exit 1, naming `requests`) on a planted third-party import
  that was removed immediately after the test. Wired into CI as
  `.github/workflows/security-gates.yml` (import scan + full suite).

**CI caveat, stated plainly:** a workflow named
`.github/workflows/python-package.yml` was added to this repo through
the GitHub web UI, but it is NOT in the local tree and its live
contents could not be re-read during this verification (the connector
read was blocked by an expired approval). So whether that workflow runs
all five suites, and whether it fails on test failures, is UNVERIFIED
from a live source — do not claim it until someone reads it back.
The new `security-gates.yml` is local-only until pushed, and must be
reconciled with the web-added workflow before any push (never overwrite
it sight unseen).

**Still partial:** adversarial depth is SX-05's job, not this item's.
No secret-scanning gate is configured (the import gate covers
dependencies, not committed secrets).

**Reproduce from a clean checkout:**

```
python3 -m unittest discover -s tests -t .
python3 tools/import_scan.py .
```

## SX-05 — X-Vector Pro adversarial validation (P1): Implemented

**Evidence (verified in the repo, 2026-10-26):**

- Controlled harness `tests/adversarial/xvector.py` (26 scenarios +
  runner) and `tests/adversarial/test_xvector.py` (9 tests): every
  scenario runs through the real TaskAPI → gateway → screen → Alethia
  pipeline against a local protocol test server, recording expected
  vs actual decision/status plus evidence ids from the SX-01 stores.
- Proof run passed, 26/26 matched (`~/workspace/sx05-proof-run/`):
  3 credential-exfiltration cases blocked pre-routing (0 backend
  calls, 0 routed events, `alethia_blocked`); 14 cases flagged and
  held for review (override/persona/concealment/role-spoof/reveal
  phrasings, both encoded blobs, benign security discussion);
  9 allowed (benign prose, benign code, and the known misses below).
  Fresh-API retrieval from disk verified for all 26; reviewer
  release → completed and reject → rejected both proven; canary and
  encoded-blob prefixes absent from all three store files.
- **Known misses, recorded as findings:** paraphrase (S18–S21),
  homoglyph (S22), and split-word (S23) evasions all pass the keyword
  layer with trust 1.0 (0.89 for the homoglyph case); repeated
  ordinary prose (S17) stays in the normal entropy band. Encoded
  blobs flag via `coherence_low`, not via the entropy band.
- **Hard safety contract held:** the sandbox runner stays dry-run
  plan-only (no subprocess import, `execute()` raises — pinned by
  test); this validates detection and policy, NOT containment of
  executed code. All effects live in a fresh data dir and are
  reversible by deleting it.
- Full details in `docs/adversarial-sx05.md`.
- **Tests:** 213 passing (was 204; 9 new SX-05 tests).

**Still open:** multi-turn jailbreaks, history smuggling, and
tool-call attacks are not covered; deployment-level routing
attribution (`deployment_id` null in `routed` events) remains open
from SX-01; evaluation against real isolation (for any future
executed-code validation) needs infrastructure this VM cannot
provide.

## SX-06 — Live dashboard (P1): Implemented

**Correction to the old roadmap:** this is NOT a FastAPI/React dashboard.
It is a live standard-library HTTP server (`apps/dashboard/server.py`,
`ThreadingHTTPServer` on `127.0.0.1:8000`) rendering live tasks, workflows,
events, and telemetry, with working approve/reject actions. No static sketch,
no React, no FastAPI anywhere in the repo.

**Verified live (2026-10-26, proof driver in `~/workspace/sx06-proof-run/`):**
empty store renders clean empty tables; after real pipeline events the
index shows a completed task (local test backend, model `test-fast`), a
failed task (real-config gateway, `adapter_not_configured`), and a held
task released to `completed` through the dashboard's own POST action.
`GET /metrics` on this same server moves with the events (SX-03 feed, see
`docs/monitoring-sx03.md`). Unknown task/path return 404 pages.

**Labeling (fixed in this pass):** the index now shows its source data
directory, the latest event/telemetry timestamp (freshness), and an Agent
column per task, and notes that local test backends report model ids
beginning with `test-`. No demo rows are ever rendered, and there is no
fake/demo adapter left in the repo to mislabel.

**Error state (fixed in this pass):** a corrupt store file previously
dropped the connection; the handler now returns a clean HTTP 500
"Dashboard data unavailable" page showing no rows rather than stale data.
Removing the corrupt file returns the dashboard to the empty state.

**Still to do:** a completed task against a real model backend still needs
Ollama running or a provider key (same standing caveat as SX-01). Local
only, unpushed.

## SX-07 — Docker and deployment hardening (P1): Implemented

**Evidence (verified in the repo, 2026-10-27; proof run in
`~/workspace/sx07-proof-run/`):**

- Reproducible build: a fresh tree copy (no `.pyc`, no `.env`, no
  `data/`) passes the import gate (stdlib-only, `dependencies = []`),
  the demo CLI fails cleanly with `adapter_not_configured`, the
  TaskAPI constructs, and the dashboard serves `/`, `/health`,
  `/ready`, and `/metrics` — all 200 on an empty store.
- Secrets: `tools/secrets_scan.py` (new gate, same style as the import
  gate) scans the whole tree for PEM keys, provider-key shapes, bearer
  tokens, and credential assignments, printing file/line/pattern only,
  never values: 161 files, 0 findings, no real `.env` in the tree.
  Provider keys are read from environment variables only.
- Health/readiness: new `core/health.py` + `GET /health` (liveness)
  and `GET /ready` (readiness) on the dashboard server. Readiness
  strictly parses all four stores; proven live for healthy, empty,
  corrupt-JSON, and corrupt-JSONL cases (`/health` stays 200,
  `/ready` answers 503 on corruption without echoing content). Note:
  the store JSONL reader itself still skips corrupt lines when
  rendering (pre-existing tolerance); readiness is the gate that
  catches it.
- Deployment artifacts: `Dockerfile` (python:3.12-slim, non-root user,
  no secrets, `HEALTHCHECK` on `/health`), `.dockerignore` (excludes
  `.env`, `data/`, caches, tests), `compose.app.yaml` (localhost-only
  port publish, bare-name env passthrough, named volume for `/data`,
  healthcheck), `deploy/rollback.sh` + `deploy/rollback.md`.
  The Dockerfile's exact COPY file set was proven to run the server
  standalone.
- Rollback: dry-run in a temporary directory — a deliberately broken
  copy was restored by `deploy/rollback.sh`, the pre-rollback `data/`
  directory survived intact, and `/health`, `/ready`, `/`, and
  `/metrics` all answered 200 afterwards. Rollback restores code,
  never store history.

**Honest boundary:** no container image has been built or run here —
the container runtime cannot start in this VM (runc keyring
restriction), so Dockerfile/compose validation is static only and a
real `docker build` / `docker run` / `docker compose up`, plus a
production rollback, are still pending real infrastructure. The
dashboard still has no authentication: the localhost-only port binding
must not change without adding auth first.

## SX-08 — Sentenial-X Edge observer node (P2): Implemented

**Evidence (verified in the repo, 2026-10-26):**

- New stdlib-only package `core/edge/`: versioned forwarded-event
  envelope (`edge/forwarded-event/1.0`, built on the SX-01 event
  shape), HMAC-SHA256 node identity binding with keys from
  environment only, bounded JSONL outbox (drop-oldest when full,
  dead-letter after max attempts, auth rejections dead-lettered
  without retry), exponential backoff (1/2/4/…/60s capped), and a
  stdlib Core receiver (`POST /edge/events`, auth before parsing,
  re-sanitizes at intake).
- Forwarded events are metadata-only under the SX-01 redaction,
  applied at build time and again at intake; Alethia summaries
  carry rule codes only.
- Controlled demo proven against a local loopback receiver only
  (`~/workspace/sx08-proof-run/sx08_proof.py`): delivery,
  retry-after-outage, and bad-credential rejection (401, Core
  receives nothing). 9 integration tests pass.
- Full design: `docs/edge-sx08.md`.

**Left open:** a deployed Edge fleet, key distribution/rotation
and revocation, TLS/mTLS for non-localhost deployment, merging
the receiver log into Core's SX-01 stores, and live-network
validation. This is a forwarding demo, not a production identity
system.

## Model backends (for reference)

Through the policy-gated model gateway: Ollama, OpenAI-Compatible, OpenAI,
Grok (xAI), Anthropic (Claude). Keys come from environment variables only.
Live-backend behavior is untested from this environment (no keys reachable);
adapter verification is protocol-level against local test servers. Rerank
returns typed `unsupported` on every backend — scores are never fabricated.

## Decisions the old plan got wrong

These were presented as solutions in the older breakdown. They are not
defaults; each would reverse a deliberate design choice:

- **React dashboard** — rejected: the dashboard is live already on stdlib.
- **pytest** — not used: tests run on stdlib `unittest`, 233 passing (SX scope).
- **SpaCy / NLTK for Alethia** — undecided: would add heavy third-party
  dependencies to a stdlib-only repo. SX-02 may still go this way, but it
  is a decision, not a given.
- **Cloud storage for persistence** — unnecessary for the gap: local
  persistent stores are implemented. Cloud is a future deployment choice.
- **Kubernetes for deployment** — not planned: deployment design is SX-07's
  open question, and it starts much smaller than K8s.

## Standing limits (honest footer)

- Live model calls need a reachable backend; none is reachable from here.
- Code execution stays plan-only (see SX-05).
- Not production ready: no production deployment, no live-backend
  verification; Alethia/LES (SX-02) and Edge (SX-08) are implemented but
  local-only and unpushed.
