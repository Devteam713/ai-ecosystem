# Sentenial-X Roadmap — Corrected to Verified State

**Repo:** `Devteam713/ai-ecosystem` · **Commit:** `ed0656aa` · **Tests:** 172 passing
**Stack:** Python 3.12, standard library only, zero third-party packages
**Corrected:** 2026-10-26, from inspection and test runs — not from the older
Airtable snapshot. (Airtable itself is not updated from here; treat this file
as the corrected record.)

## Status at a glance

| ID | Feature | Status | Priority |
|----|---------|--------|----------|
| SX-01 | Live telemetry and evidence pipeline | Implemented — live proof run still to do | P0 |
| SX-02 | Alethia semantic survivability | Up next | P0 |
| SX-03 | Prometheus and Grafana monitoring | Up next | P1 |
| SX-04 | Automated testing and security gates | Implemented — adversarial depth is SX-05 | P1 |
| SX-05 | X-Vector Pro adversarial validation | Backlog | P1 |
| SX-06 | Live dashboard (stdlib server, not FastAPI/React) | Implemented | P1 |
| SX-07 | Docker and deployment hardening | Backlog | P1 |
| SX-08 | Sentenial-X Edge observer node | Backlog | P2 |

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

## SX-02 — Alethia semantic survivability (P0): Up next

**Current state:** heuristic input screening only
(`core/model_gateway/screening.py`, 7 patterns). It flags; it never blocks
alone. There is no trust-vector module and no linguistic entropy module yet.

**Next:** define trust vectors, linguistic entropy inputs and outputs,
policy decisions, and evidence records. Test authorized and adversarial cases
with deterministic results.

## SX-03 — Prometheus and Grafana monitoring (P1): Up next

**Current state:** none. No metrics exporter, Grafana dashboard, or alert
rules exist in the repo. Telemetry exists (metadata-only) but nothing exports
it to Prometheus.

**Next:** exporter, Grafana dashboard, alert rules. Entropy and drift metrics
follow SX-02.

## SX-04 — Automated testing and security gates (P1): Implemented

**Evidence (verified):**

- 172 tests passing, confirmed by independent runs (was 83, then 141).
- GitHub Actions workflow (`.github/workflows/python-package.yml`) running
  tests on push.

**Still partial:** adversarial depth is SX-05's job, not this item's.
Dependency and secret scanning gates are not yet configured.

## SX-05 — X-Vector Pro adversarial validation (P1): Backlog

**Current state:** adversarial tests assert rejection only; the sandbox
runner is dry-run plan-only by design (executing agent-proposed code is the
attack vector this system defends against, and container isolation does not
work in this VM).

**Next:** controlled adversarial simulations with diverse scenarios, inside
the plan-only constraint unless real isolation becomes available.

## SX-06 — Live dashboard (P1): Implemented

**Correction to the old roadmap:** this is NOT a FastAPI/React dashboard.
It is a live standard-library HTTP server (`apps/dashboard/server.py`,
`ThreadingHTTPServer` on `127.0.0.1:8000`) rendering live tasks, workflows,
events, and telemetry, with working approve/reject actions. No static sketch,
no React, no FastAPI anywhere in the repo.

**Still to do:** live-backend data (needs a backend) and the SX-03
monitoring feed.

## SX-07 — Docker and deployment hardening (P1): Backlog

**Current state:** `compose.yaml` is local-only Ollama for development. No
production deployment, no tested health checks, no tested rollback
procedures. Note: containers cannot start in this VM (runc keyring
restriction), so deployment hardening must be proven on real infrastructure.

**Next:** production deployment design, health checks, rollback drills.

## SX-08 — Sentenial-X Edge observer node (P2): Backlog

**Current state:** nothing built. Depends on the Core event schema and
security model being stable (SX-01, SX-04).

**Next, after the core is solid:** authenticated event forwarding, node
identity binding, retry handling, privacy boundaries.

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
- **pytest** — not used: tests run on stdlib `unittest`, 172 passing.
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
  verification, Alethia/LES and Edge unbuilt.
