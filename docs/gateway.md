# Model gateway

Fully working core under `core/model_gateway/`. Standard library only.

## Pipeline (`service.py`)

1. `contracts.validate_request` — shape validation only.
2. `screening.screen_request_texts` — heuristic flags (reason codes
   only, never content). Flags never block by themselves; the result
   carries `screened` and telemetry records a `screened` event.
3. `policy.check` — budgets (output tokens, input chars, timeout),
   operation/task-type group allowlists, local-only restriction, and
   the optional `allowed_tools` allowlist.
4. `routing.select_group` — strategy order from `configs/routing.yaml`,
   intersected with allowlists; capability and local-only filtering happen
   at deployment level.
5. `scheduler` — per-deployment queue limits; least-loaded selection with
   round-robin tie-breaking; checkout/checkin around the adapter call.
6. `recovery` — attempt budget. Total attempts (initial + retries +
   failover) never exceed `limits.max_inference_attempts`. Only retryable
   adapter errors are retried; validation/policy/queue errors fail fast.
   Elapsed time is checked against `limits.timeout_ms` before each attempt.
7. Adapter call — `ollama` or `openai_compatible`, real HTTP via `urllib`.
   There is no fake adapter and no silent fallback: an empty registry
   or an unreachable backend fails with `adapter_not_configured`.
8. `validation.validate_response` — json_schema (types, required,
   additionalProperties), tool-call shape (requires the declared
   `tool_calls` capability and, when set, the policy allowlist), or text
   type.
9. `telemetry` — metadata only (ids, group, deployment, timings, outcome,
   screened reason codes). Prompt and response content are never recorded.

Failures are `GatewayError` with a machine-readable `code`
(`invalid_request`, `not_authorized`, `limit_exceeded`,
`no_eligible_deployment`, `queue_full`, `adapter_error`,
`adapter_timeout`, `adapter_not_configured`, `unsupported_operation`,
`response_validation_failed`,
`max_attempts_exceeded`, `internal_error`). Unexpected exceptions are
converted to `internal_error` with a generic message; tracebacks and
request content are never returned to callers.

## Headers do not grant authorization

Validation checks shape. Authorization lives in `policy.py`:

- `local_only=true` restricts routing to local deployments only.
  `local_only=false` does not authorize remote execution; remote routing
  still requires an eligible remote deployment and policy allowlists.
- `persist_content=false` prohibits gateway persistence of content.
  Telemetry stores metadata only regardless; task records persist
  metadata always and content only when `persist_content` is true.

## Adapters

- `adapters/ollama.py` — real HTTP: `POST {base_url}/api/chat` for
  generate, `POST {base_url}/api/embeddings` for embed, `GET
  {base_url}/api/tags` for `health()`. Default base
  `http://localhost:11434`, overridable via deployment config or
  `OLLAMA_BASE_URL`. No API key. Error mapping: connection refused ->
  `adapter_not_configured` (non-retryable); timeout -> `adapter_timeout`
  (retryable); non-2xx -> `adapter_error` (retryable only for 429/5xx);
  malformed JSON / missing fields -> `adapter_error` (non-retryable).
  Rerank -> `unsupported_operation` (scores are never fabricated).
- `adapters/openai_compatible.py` — real HTTP: `POST
  {base_url}/v1/chat/completions` for generate, `POST
  {base_url}/v1/embeddings` for embed, `GET {base_url}/v1/models` for
  `health()`. Base URL from deployment config or
  `OPENAI_COMPATIBLE_BASE_URL`; Bearer key from
  `OPENAI_COMPATIBLE_API_KEY` only — never hardcoded, never logged,
  never in configs. Missing key or base URL, or a refused connection,
  raises `adapter_not_configured` before any network use. Rerank ->
  `unsupported_operation`.
- Rerank has no deployment on purpose: neither shipped backend exposes
  a rerank endpoint, and this repo never fabricates rerank scores.

## Registry and configs

`configs/models.yaml` names real backend deployments: each entry has a
backend type (`ollama` or `openai_compatible`), a `base_url`, and a
`model` field. **The operator must set `model` to a model their backend
actually serves.** The shipped placeholder `OPERATOR_SET_MODEL` is
intentionally not a real model; no specific model is claimed to be
installed anywhere. A call against the placeholder fails at the backend
with a typed adapter error.

## Tests use local protocol servers, not fakes

Deterministic adapter tests run against local HTTP servers under
`tests/helpers/` (stdlib `http.server`, labeled test-only in their
files) that speak the real Ollama / OpenAI-compatible protocols,
including failure injection (N×503 then success, malformed JSON,
delays). The adapter code under test is the real HTTP code; only the
backend endpoint is local. Product code never imports anything from
`tests/`.

## Live-backend status

**UNTESTED from this build environment.** No live Ollama or
OpenAI-compatible backend was reachable here, so no live call is
claimed. Adapter behavior is verified at the protocol level against the
local test servers. Live verification is an open item for an environment
with a backend: start Ollama (or set the OpenAI-compatible env vars),
set the `model` fields, and run `python3 -m apps.cli.main demo`.

## Example request (smoke — requires a real backend)

```json
{
  "headers": {
    "schema_version": "1.0",
    "request_id": "req_001",
    "task_id": "task_042",
    "agent_id": "knowledge_agent",
    "operation": "generate",
    "task_type": "extract",
    "routing": {"strategy": "policy_default"},
    "requirements": {"output_mode": "json_schema", "capabilities": ["structured_output"]},
    "limits": {"timeout_ms": 10000, "max_output_tokens": 128, "max_inference_attempts": 2},
    "privacy": {"local_only": true, "persist_content": false}
  },
  "payload": {
    "messages": [{"role": "user", "content": "Extract the project name from: Project Atlas."}],
    "response_schema": {"type": "object", "properties": {"project": {"type": "string"}}, "required": ["project"], "additionalProperties": false}
  }
}
```

Run it with `python3 -m apps.cli.main demo`. With no backend reachable
it prints backend setup instructions and exits nonzero — it never
prints fabricated model output.
