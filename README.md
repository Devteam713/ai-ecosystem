# Sentenial-X AI Ecosystem

Policy-governed AI orchestration, evidence-first workflows, and controlled model routing.

> Security that thinks ahead. Detect intent. Neutralize risk.

## Overview

Sentenial-X AI Ecosystem is a modular Python platform for orchestrating AI workloads through a centralized model gateway, explicit policy enforcement, bounded execution, response validation, and lifecycle telemetry.

The project is designed to separate:
- task orchestration from model execution
- agent logic from infrastructure concerns
- knowledge and memory systems from runtime controls
- operational tooling from core workflow logic

Its guiding principles are:

- Policy first: validate requests and enforce authorization, model allowlists, budgets, and deployment restrictions before inference.
- Evidence first: capture execution metadata and task outcomes for traceability, review, and investigation.
- Bounded execution: constrain retries, queue sizes, context limits, and tool capabilities.
- Explicit trust boundaries: distinguish model output from deterministic demo/test responses.
- Human oversight: rely on approval gates and proposed patches instead of unrestricted autonomous action.
- Reproducibility: maintain contracts, controlled configuration, and documented implementation status.

This repository provides the foundation for integrating Sentenial-X Core, the Alethia semantic survivability protocol, X-Vector Pro validation, and Sentenial-X Edge.

## Current Implementation Status

This project is an early-stage foundation and should be treated as a documented architectural prototype rather than a deployment-ready production system.

| Component | Status |
|---|---|
| Model gateway | Implemented modules; behavior should be verified with tests |
| Request contracts and policy | Implemented modules; enforcement needs validation |
| Routing and scheduling | Implemented modules; capacity and selection rules require testing |
| Recovery and response validation | Implemented modules; failure handling must be checked |
| Fake model adapter | Deterministic test/demo adapter |
| Ollama adapter | Local HTTP integration |
| OpenAI-compatible adapter | API-compatible integration via environment-based credentials |
| API | In-memory task submission and status tracking |
| CLI | Submit, status, and demo commands |
| Workflow orchestration | Linear approval-gated execution model |
| Dashboard | Static prototype; no live data integration |
| Tool sandbox | Dry-run planner; execution intentionally disabled |
| Knowledge and memory | Modules exist; persistence/lifecycle behavior requires verification |
| Model training | Planning interface only; no training runs |
| Deployment | Local development guidance only |
| Alethia / LES | Roadmap item unless implemented elsewhere |

Important: the existence of modules does not imply product readiness. Validate implementation details, run tests, and inspect actual execution behavior before treating components as production-safe.

## Architecture

```text
User / Client
     |
     v
CLI or API
     |
     v
Task Contracts and Validation
     |
     v
Policy and Authorization
     |
     v
Model Gateway
     |
     +--> Model Registry
     |
     +--> Routing
     |
     +--> Scheduler and Queue Limits
     |
     +--> Recovery and Bounded Retries
     |
     v
Model Adapter
     |
     +--> Fake Adapter (tests/demo)
     +--> Ollama (local model service)
     +--> OpenAI-Compatible Endpoint
     |
     v
Response Validation
     |
     v
Lifecycle Telemetry and Task Result
     |
     +--> Evidence / Persistence (verification required)
     +--> Operational Dashboard (integration pending)
     +--> Prometheus / Grafana (roadmap)
```

## Agent fleet

105 learning-wired agents under `agents/` (8 departments, 10 teams), each
with an `AGENT.md` job file stating what it is supposed to do, what it must
never do, and when it hands off — see
[`agents/AGENTS_INDEX.md`](agents/AGENTS_INDEX.md) and
[`agents/ORG_CHART.md`](agents/ORG_CHART.md). Legacy modules
(`agents/analyst/`, `builder/`, `cyber/`, `knowledge/`) predate the fleet
and are not counted in the 105; see [`agents/README.md`](agents/README.md).

Honest data labels: as of the 2026-12-25 live-connectors audit, 27 agents
run on real data through authorized connectors/public APIs, 29 are gated on
an owner connection/approval, and 49 use supplied-file data only. Bundled
demo data is synthetic and labeled; missing data is reported as
`unavailable`, never invented. Trading agents are paper-only. Security
agents are defensive / authorized-target only: detection, triage,
hardening, and reporting — no exploit execution, payloads, credential
attacks, or third-party scanning.

A controlled sandbox tests the whole fleet (970 scenarios: 925 pass,
0 fail, 45 not applicable at the 2026-12-24 run) with per-agent behavior
reports in [`sandbox/`](sandbox/). The public live feed is
[`sandbox/fleet-live.json`](sandbox/fleet-live.json), regenerated after
each training/supervision cycle; private values are withheld from it.

See [`SECURITY.md`](SECURITY.md) for the security policy and reporting.

## Development

Python 3.12+. Run tests with `pytest -q` from the repo root, or per agent: `python3 -m unittest discover -s tests` inside `agents/<name>/`.
