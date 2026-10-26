# Sentenial-X API

The Sentenial-X API provides an HTTP interface for submitting tasks to the `ai-ecosystem` model gateway and checking their status.

The API is designed to keep request handling separate from model execution, allowing the shared gateway to enforce request contracts, policy rules, model routing, scheduling, recovery, response validation, and metadata-only telemetry.

## Current implementation status

| Capability | Status |
|---|---|
| Task submission | Implemented |
| Task status lookup | Implemented |
| Model gateway integration | Implemented |
| Task storage | In-memory; not durable |
| Lifecycle events | In-memory event emitter |
| Authentication and authorization at the HTTP boundary | Must be verified |
| Durable evidence persistence | Requires verification |
| Production deployment | Not established |

**Important:** in-memory task state is lost when the API process restarts. Do not treat this implementation as a durable production service.

## Architecture

```text
Client
  |
  v
Sentenial-X API
  |
  +--> Validate request
  |
  +--> Submit task to model gateway
  |       |
  |       +--> Policy and eligibility checks
  |       +--> Model routing and scheduling
  |       +--> Configured model adapter
  |       +--> Response validation
  |       +--> Metadata-only telemetry
  |
  +--> Track task status in memory
  |
  +--> Return task result or status
```

The gateway is the shared execution boundary. API handlers should not call model adapters directly or bypass gateway policy.

## Project location

```text
ai-ecosystem/
└── apps/
    └── api/
        ├── README.md
        ├── __init__.py
        └── app.py
```

## Requirements

- Python version compatible with the project's `pyproject.toml`
- The `ai-ecosystem` project dependencies and package layout
- A valid model and policy configuration for the selected gateway adapter

The fake adapter is intended for deterministic tests and demonstrations. Ollama uses a local HTTP endpoint. The OpenAI-compatible adapter obtains its API key from environment configuration.

## Configuration

Start with the project's environment template and configuration files:

- `.env.example`
- `configs/models.yaml`
- `configs/routing.yaml`
- `configs/gateway_policy.yaml`

Use environment variables for secrets. Never commit API keys, credentials, or production secrets to the repository.

For local model execution, configure the Ollama endpoint as required by the adapter. For an OpenAI-compatible provider, supply the required API key through the environment.

Consult the actual configuration schemas and `core/model_gateway/adapters/` implementation for supported values. Do not assume an environment variable name or endpoint is supported unless it is defined in the code.

## Running the API

From the `ai-ecosystem/` directory, use the project's configured Python environment.

Inspect `apps/api/app.py` to confirm the application object and supported startup method. If it exposes a FastAPI application named `app`, a typical development command is:

```bash
python -m uvicorn apps.api.app:app --reload
```

If Uvicorn is not installed or the application uses a different entry point, use the project's actual dependency and startup configuration.

Do not use the development reload server as a production deployment strategy.

## API workflow

### 1. Submit a task

Send a request using the request schema accepted by `apps/api/app.py`.

The API should validate the incoming request, submit the task through the model gateway, and return the task identifier and available status information.

Example workflow, using placeholder values:

```text
Client
  -> Submit task
  <- Task identifier and initial status
```

The precise endpoint, HTTP method, request fields, and response format are defined by the current API implementation. Check `app.py` before relying on a specific route or payload.

### 2. Check task status

Use the task identifier returned during submission to retrieve the task's current status.

Because task state is held in memory, status lookup works only while the relevant state remains available in the running process.

### 3. Inspect the result

When gateway execution completes, retrieve the result using the response shape implemented by the API. Errors and unsuccessful execution should be handled explicitly by clients.

## Security boundaries

The API and gateway should preserve these boundaries:

- **Request validation:** reject malformed or unsupported input.
- **Policy enforcement:** use the shared gateway policy rather than allowing API handlers to select unrestricted models or capabilities.
- **Secret handling:** read credentials from environment configuration and avoid logging them.
- **Telemetry:** record operational metadata without recording prompt or response content in metadata-only telemetry.
- **Tool execution:** do not bypass the configured tool permissions or sandbox controls.
- **Persistence:** do not claim durable evidence storage until storage, recovery, and integrity behavior have been tested.

The current sandbox runner is a dry-run planner, not an execution environment. Treat proposed patches and planned actions as untrusted until reviewed and validated.

## Testing

Run tests from the project root.

```bash
python -m unittest discover -s tests -v
```

To run the API-to-gateway integration test:

```bash
python -m unittest tests.integration.test_api_gateway -v
```

These commands describe how to invoke the tests; they do not imply that the test suite has passed. Record actual results from the environment where the tests are run.

## Known limitations

1. **In-memory task storage:** task state is not durable across restarts.
2. **Deployment readiness:** production deployment and operational hardening have not been established.
3. **Persistence verification:** evidence durability, integrity, backups, and recovery remain unverified.
4. **HTTP security:** verify authentication, authorization, request limits, and error handling before exposing the API outside a trusted development environment.
5. **Observability:** metadata telemetry and lifecycle events do not by themselves establish a complete Prometheus/Grafana monitoring pipeline.

## Roadmap

- **SX-01:** verify real-event ingestion, task persistence, and API behavior.
- **SX-03:** expose drift and linguistic entropy metrics through Prometheus and Grafana.
- **SX-04:** establish automated test, dependency, and security gates.
- **SX-06:** connect the operational dashboard to live API data and distinguish test data from real data.
- **SX-07:** harden deployment, secrets handling, health checks, and rollback procedures.

Alethia/LES integration should connect linguistic entropy and trust-vector signals to the shared policy and evidence pipeline only after the interfaces and enforcement behavior are validated.

## Production readiness checklist

Before exposing this API to production traffic:

- [ ] Verify request and response schemas against the implementation.
- [ ] Add and test authentication and authorization at the API boundary.
- [ ] Define request size, rate, and execution-time limits.
- [ ] Implement durable task and evidence persistence if required.
- [ ] Validate redaction and metadata-only logging behavior.
- [ ] Add health checks, metrics, and actionable alerts.
- [ ] Test restart recovery, failure handling, and gateway timeouts.
- [ ] Run the automated test suite and record the results.
- [ ] Review deployment configuration and secret management.

The API is one entry point into Sentenial-X. Its role is to expose controlled task submission and status access while keeping execution policy centralized in the model gateway.

