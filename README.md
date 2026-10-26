
# Sentenial-X AI Ecosystem

**Policy-Governed AI Orchestration, Evidence-First Workflows, and Controlled Model Routing**

> Security that thinks ahead. Detect intent. Neutralize risk.

## 1. Overview

The Sentenial-X AI Ecosystem is a modular Python platform for orchestrating AI tasks through a centralized model gateway, explicit policy controls, bounded recovery, response validation, lifecycle telemetry, and controlled tool access.

The architecture separates task orchestration from model execution, agent logic, knowledge management, and operational tooling.

The project is designed around these principles:

- **Policy first:** validate requests and enforce authorization, model allowlists, budgets, and deployment restrictions before inference.
- **Evidence first:** record execution metadata and task outcomes to support traceability and investigation.
- **Bounded execution:** constrain retries, queue sizes, context limits, and tool capabilities.
- **Explicit trust boundaries:** distinguish real model output from deterministic test and demo responses.
- **Human oversight:** use approval gates and proposed patches rather than unrestricted autonomous execution.
- **Reproducibility:** maintain testable contracts, controlled configuration, and documented implementation status.

This repository is the foundation for integrating Sentenial-X Core, the Alethia linguistic semantic survivability protocol, X-Vector Pro validation, and Sentenial-X Edge.

## 2. Current Implementation Status

The following status reflects the documented repository structure. It is not a claim that every component has been independently tested or verified in production.

| Component | Documented status |
|---|---|
| Model gateway | Implemented modules; verify behavior with tests |
| Request contracts and policy | Implemented modules; test enforcement |
| Routing and scheduling | Implemented modules; test limits and selection |
| Recovery and response validation | Implemented modules; verify failure handling |
| Fake model adapter | Deterministic test/demo adapter |
| Ollama adapter | Local HTTP integration |
| OpenAI-compatible adapter | API-compatible integration using environment-based credentials |
| API | In-memory task submission and status |
| CLI | Submit, status, and demo commands |
| Workflow orchestration | Linear workflows with approval gates |
| Dashboard | Static prototype; no live data integration |
| Tool sandbox | Dry-run planner; execution is intentionally disabled |
| Knowledge and memory | Modules exist; verify persistence and lifecycle behavior |
| Model training | Planning interface only; no training runs |
| Deployment | Local development guidance; no deployed environment established |
| Alethia / LES | Integration remains a roadmap item unless implemented elsewhere |

**Important:** module existence does not establish production readiness. Validate the implementation, run the test suite, and inspect actual execution results before changing any component to production-ready.

## 3. Architecture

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

Supporting subsystems include:

- **Agents:** knowledge, builder, and analyst.
- **Orchestration:** linear workflows and approval gates.
- **Knowledge:** document ingestion, retrieval, and provenance.
- **Memory:** session records, project records, and retention logic.
- **Tools:** registry, restricted workspace reader, patch proposer, and dry-run sandbox.
- **Model Lab:** dataset utilities, evaluation helpers, and a training-plan interface.

## 4. Repository Structure

```text
ai-ecosystem/
├── apps/
│   ├── api/
│   ├── cli/
│   └── dashboard/
├── core/
│   ├── model_gateway/
│   │   └── adapters/
│   ├── contracts/
│   ├── events/
│   ├── orchestrator/
│   └── policy/
├── agents/
│   ├── knowledge/
│   ├── builder/
│   └── analyst/
├── tools/
│   ├── registry/
│   ├── workspace_reader/
│   ├── patch_proposer/
│   └── sandbox_runner/
├── knowledge/
│   ├── ingestion/
│   ├── retrieval/
│   └── provenance/
├── memory/
│   ├── sessions/
│   ├── projects/
│   └── retention/
├── model_lab/
│   ├── datasets/
│   ├── training/
│   ├── evaluation/
│   └── registry/
├── configs/
├── tests/
│   ├── gateway/
│   ├── unit/
│   ├── integration/
│   ├── end_to_end/
│   └── adversarial/
├── deploy/
├── docs/
├── .env.example
├── .gitignore
├── compose.yaml
├── pyproject.toml
└── README.md
```

Refer to `docs/architecture.md`, `docs/gateway.md`, `docs/safety.md`, and `docs/yaml-subset.md` for detailed subsystem contracts and constraints.

## 5. Requirements

- Python version compatible with `pyproject.toml`.
- Git.
- An installed Python environment and test runner.
- Optional: Ollama and a locally available model for local inference.
- Optional: an OpenAI-compatible endpoint and its corresponding credential.

The core package is documented as standard-library-only. Confirm optional development dependencies and test commands in `pyproject.toml` before installation.

## 6. Local Setup

From the repository root:

```bash
python -m venv .venv
```

Activate the environment.

Linux/macOS:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the project using the packaging configuration actually present in `pyproject.toml`:

```bash
python -m pip install -e .
```

If editable installation is not configured, follow the packaging instructions in `pyproject.toml` rather than adding dependencies blindly.

Prepare local configuration:

```bash
cp .env.example .env
```

On Windows, copy `.env.example` to `.env` manually or use PowerShell:

```powershell
Copy-Item .env.example .env
```

Populate only the environment variables required for your chosen adapter. Never commit `.env`, credentials, or production secrets.

## 7. Running the Platform

### CLI

The CLI provides documented `submit`, `status`, and `demo` commands.

Inspect its supported arguments:

```bash
python -m apps.cli.main --help
```

If the CLI uses a different entry point in `pyproject.toml`, use the configured entry point.

### API

Inspect the API's supported startup interface before launching it:

```bash
python -m apps.api.app
```

If the module does not define a runnable entry point, use the documented ASGI application target and an installed ASGI server.

**Current limitation:** task storage is described as in-memory. Do not assume submitted tasks survive a process restart or that the API is production-ready.

### Ollama

The optional Compose configuration provides a local Ollama service.

Inspect the configuration before starting it:

```bash
docker compose config
```

Start the service when required:

```bash
docker compose up -d
```

Verify the configured model is available and that the Ollama adapter can reach the local service. The Compose service is optional and is not required for tests using the fake adapter.

### Dashboard

Open `apps/dashboard/index.html` in a browser to inspect the static prototype.

The current page is not connected to live API data. Treat any sample information as illustrative, not operational telemetry.

## 8. Model Gateway

The model gateway is the central inference boundary.

The documented processing sequence is:

1. Validate request contracts and headers.
2. Enforce model eligibility, allowlists, budgets, and local-only restrictions.
3. Select an appropriate deployment using routing configuration.
4. Schedule work within configured queue and deployment limits.
5. Invoke the selected adapter.
6. Validate the response schema and tool-call structure.
7. Apply bounded recovery or escalation where permitted.
8. Emit execution metadata and lifecycle telemetry.

Configuration files:

- `configs/models.yaml`
- `configs/routing.yaml`
- `configs/gateway_policy.yaml`

The gateway must reject requests that violate configured authorization, capability, budget, or context limits. Retries must never exceed their configured maximum attempts.

## 9. Agents and Workflows

The initial agents are thin gateway-backed wrappers.

| Agent | Responsibility |
|---|---|
| Knowledge | Knowledge-oriented tasks |
| Builder | Build and code-related tasks |
| Analyst | Analysis-oriented tasks |

Shared request construction lives in `agents/_common.py` to reduce inconsistent request headers.

The orchestrator currently documents linear workflow execution with approval gates. More advanced parallel execution, autonomous planning, and persistent workflow recovery must not be assumed without implementation and tests.

Example workflow configuration:

`configs/workflows/example.yaml`

## 10. Safety and Tool Controls

### Workspace reader

`tools/workspace_reader/reader.py` is documented to restrict file access to a configured workspace root and reject paths outside it.

Test path traversal, symlink behavior, and unauthorized reads.

### Patch proposer

`tools/patch_proposer/proposer.py` prepares patch proposals. A proposed change must not be treated as approved or applied merely because it was generated.

### Sandbox runner

`tools/sandbox_runner/runner.py` is a dry-run planner.

Execution is intentionally disabled, and `execute()` is documented to raise rather than launch a subprocess.

Do not describe the platform as capable of autonomous command execution until a separately designed, permission-controlled, isolated execution mechanism exists and has been validated.

### Secrets and sensitive data

- Keep credentials in environment variables or an appropriate secrets manager.
- Never commit API keys or real `.env` files.
- Keep telemetry metadata-only where specified.
- Avoid logging prompts, model outputs, secrets, or sensitive document content by default.
- Validate permissions before model calls and tool access.
- Apply retention and deletion policies to persisted data.
- Use isolated, authorized environments for adversarial validation.

## 11. Knowledge and Memory

The knowledge subsystem contains:

- `knowledge/ingestion/ingest.py`
- `knowledge/retrieval/retrieve.py`
- `knowledge/provenance/provenance.py`

These modules cover document ingestion, retrieval, and source tracking.

The memory subsystem contains session, project, and retention modules.

Verify whether each subsystem uses durable storage or in-memory structures before relying on it across process restarts. Provenance should preserve source identifiers and retrieval context without exposing unnecessary sensitive content.

## 12. Testing and Validation

The repository documents six gateway test suites containing 39 gateway tests, in addition to unit, integration, end-to-end, and adversarial tests.

Run the gateway suite:

```bash
python -m unittest discover -s tests/gateway -v
```

Run unit tests:

```bash
python -m unittest discover -s tests/unit -v
```

Run integration tests:

```bash
python -m unittest discover -s tests/integration -v
```

Run end-to-end tests:

```bash
python -m unittest discover -s tests/end_to_end -v
```

Run adversarial tests:

```bash
python -m unittest discover -s tests/adversarial -v
```

Run the complete suite:

```bash
python -m unittest discover -s tests -v
```

These commands assume the tests use Python's standard `unittest` discovery conventions. If the project uses a different runner, follow the actual project configuration.

Test coverage should verify:

- Policy boundaries and deployment allowlists.
- Capability filtering and context limits.
- Queue capacity and retry budgets.
- Response and tool-call validation.
- Workflow and memory behavior.
- Workspace-reader and sandbox safety.
- API-to-gateway integration.
- End-to-end demo flow.
- Rejection of adversarial inputs.

A documented test count is not a test result. Record the actual pass/fail outcome and investigate failures before declaring the build healthy.

## 13. Product Roadmap

| ID | Priority | Work item | Acceptance goal |
|---|---|---|---|
| SX-01 | P0 | Live telemetry and evidence pipeline | Verify real event ingestion, persistence, API behavior, and traceability. |
| SX-02 | P0 | Alethia semantic survivability | Connect trust vectors, linguistic entropy, and policy decisions to Core. |
| SX-03 | P1 | Prometheus and Grafana | Export drift and entropy metrics; validate dashboards and alerts. |
| SX-04 | P1 | Automated test and security gates | Run reproducible CI tests and dependency/security checks. |
| SX-05 | P1 | X-Vector Pro validation | Add controlled adversarial simulations with evidence and reversible actions. |
| SX-06 | P1 | Operational dashboard | Connect dashboard views to live API data and identify fake/demo output. |
| SX-07 | P1 | Deployment hardening | Verify builds, secret handling, health checks, and rollback procedures. |
| SX-08 | P2 | Sentenial-X Edge observer | Define lightweight event forwarding and trust/identity binding. |

### Execution order

**First:** establish a trustworthy event and evidence contract in SX-01.

**Second:** integrate Alethia in SX-02 against that contract.

**Third:** expose measurable signals through SX-03 and establish automated regression gates through SX-04.

**Then:** validate controlled adversarial behavior, connect the dashboard to real data, harden deployment, and expand toward Edge.

Keep SX-04 moving alongside the P0 work so every new capability has repeatable tests.

## 14. Acceptance Criteria for the First Milestone

SX-01 is ready to be marked complete only when the implementation demonstrates all of the following:

- A real test event enters the system through a supported interface.
- The event passes the intended validation and policy path.
- The event's execution produces traceable metadata and an outcome.
- Evidence survives a process restart if durable persistence is part of the accepted requirement.
- The API returns the correct task state and associated trace information.
- Sensitive content and secrets are excluded from metadata telemetry.
- Integration tests reproduce the result from a clean environment.

Until these checks pass, SX-01 remains in progress.

## 15. Production Readiness

This repository is an evolving development foundation, not a declaration of production readiness.

Before production use, verify:

- Durable storage and backup/restore behavior.
- Authentication, authorization, and network exposure.
- Configuration and secret management.
- Request limits, timeouts, concurrency, and recovery behavior.
- Dependency security and automated CI enforcement.
- Monitoring, alert delivery, and incident investigation.
- Data retention and deletion controls.
- Deployment rollback and recovery procedures.
- Security testing against realistic, authorized scenarios.

## 16. Contributing

Keep changes focused, preserve module boundaries, and add tests for behavior changes.

Before submitting a change:

1. Review the relevant contracts and configuration.
2. Run the affected tests.
3. Run the full test suite when practical.
4. Update documentation when implementation status changes.
5. Identify new dependencies and security implications.
6. Never describe a stub, demo, dry-run, or planned feature as operational.

## 17. Project Direction

Sentenial-X is intended to evolve into an evidence-first, policy-governed cybersecurity and AI orchestration platform.

The immediate objective is not to maximize the number of modules. It is to establish a verified end-to-end foundation that can safely support Alethia's semantic survivability controls, X-Vector Pro validation, operational monitoring, and distributed Edge observers.

**Build the evidence pipeline first. Validate every layer. Expand only when the results justify it.**

