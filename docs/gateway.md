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
7. Adapter call — `ollama`, `openai_compatible`, `openai`, `grok`, or
   `anthropic`, real HTTP via `urllib`. There is no fake adapter and
   no silent fallback: an empty registry or an unreachable backend
   fails with `adapter_not_configured`.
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
- `adapters/openai_compatible.py` also serves the `openai` deployment
  type (same API shape): default base `https://api.openai.com/v1`,
  Bearer key from `OPENAI_API_KEY` (falling back to
  `OPENAI_COMPATIBLE_API_KEY` if that is already set). Embeddings
  supported; rerank -> `unsupported_operation`.
- `adapters/grok.py` — thin subclass of the OpenAI-compatible adapter
  for xAI's Grok API (same chat/models shape, default base
  `https://api.x.ai/v1`, Bearer key from `XAI_API_KEY` only). The one
  difference: xAI exposes no embeddings endpoint, so `embed` raises
  `unsupported_operation` — vectors are never fabricated. Rerank ->
  `unsupported_operation`.
- `adapters/anthropic.py` — Anthropic's native Messages API (not
  OpenAI-shaped, so its own implementation): `POST
  {base_url}/v1/messages` with an `x-api-key` header and an
  `anthropic-version` header (2023-06-01); key from
  `ANTHROPIC_API_KEY` only. System turns split into a separate
  `system` field; `text` content blocks concatenate into the output;
  `tool_use` blocks map to the gateway's tool-call shape; the
  `usage` block (`input_tokens`/`output_tokens`) is carried on the
  response when present. Anthropic exposes no embeddings endpoint and
  no models-list endpoint, so `embed` AND `health()` raise
  `unsupported_operation` — health is not faked against an unrelated
  endpoint. Rerank -> `unsupported_operation`.
- Rerank has no deployment on purpose: no shipped backend exposes
  a rerank endpoint, and this repo never fabricates rerank scores.
  Grok and Anthropic likewise have no embedding deployment.

## Registry and configs

`configs/models.yaml` names real backend deployments: each entry has a
backend type (`ollama`, `openai_compatible`, `openai`, `grok`, or
`anthropic`), a `base_url`, and a `model` field. **The operator must
set `model` to a model their backend actually serves.** The shipped
placeholder `OPERATOR_SET_MODEL` is intentionally not a real model; no
specific model is claimed to be installed anywhere. A call against the
placeholder fails at the backend with a typed adapter error. Remote
deployments (`is_local: false`) are excluded from `local_only=true`
requests by the policy filter; only local Ollama deployments serve
those.

## Tests use local protocol servers, not fakes

Deterministic adapter tests run against local HTTP servers under
`tests/helpers/` (stdlib `http.server`, labeled test-only in their
files) that speak the real Ollama / OpenAI-compatible / Anthropic
Messages protocols, including failure injection (N×503 then success,
malformed JSON, delays, 401 auth failures). The adapter code under
test is the real HTTP code; only the backend endpoint is local.
Product code never imports anything from `tests/`.

## Live-backend status

**UNTESTED from this build environment.** No live Ollama,
OpenAI-compatible, OpenAI, Grok, or Anthropic backend was reachable
here, so no live call is claimed for any provider. Adapter behavior is
verified at the protocol level against the local test servers. Live
verification is an open item for an environment with a backend and
keys: set the provider key env var (`OPENAI_API_KEY`, `XAI_API_KEY`,
or `ANTHROPIC_API_KEY`), set the `model` fields, and run
`python3 -m apps.cli.main demo`.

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
