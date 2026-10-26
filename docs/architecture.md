# Architecture

```
ai-ecosystem/
  apps/
    api/          Task submission + status (TaskAPI), gateway-backed, shared store
    cli/          argparse CLI: submit / status / demo, shared store
    dashboard/    Live http.server dashboard over the shared store
  core/
    store/        Shared on-disk JSON/JSONL store (tasks, workflows, events, telemetry)
    orchestrator/ Workflow state machine: sequence, branches, approval gates, failure jumps
    model_gateway/ Gateway (see docs/gateway.md) + heuristic input screening
    contracts/    Shared request/result schemas
    policy/       Re-export of the gateway policy + budget helpers
    events/       Task lifecycle events + emitter (optional JSONL persistence)
  agents/         knowledge (retrieval + gateway) / builder (gateway + patch proposer)
                  / analyst (gateway analysis)
  tools/          registry, workspace_reader (root-confined),
                  patch_proposer (real diffs, apply-to-text, never writes),
                  sandbox_runner (dry-run plan only — see docs/safety.md)
  knowledge/      ingestion / keyword retrieval / provenance (persisted to disk)
  memory/         sessions / projects / retention (persisted; expiry deletes from disk)
  model_lab/      datasets / training (real stdlib Naive Bayes) /
                  evaluation (real metrics) / registry (persisted artifacts)
  configs/        models.yaml, routing.yaml, gateway_policy.yaml + examples
  tests/          unit / integration / end_to_end / adversarial / gateway / helpers
                  (helpers = test-only local protocol servers, never product code)
```

## Request flow

```
caller (app, agent, orchestrator)
  -> GatewayService.infer(request)
    -> contracts.validate_request      (shape only, never authorization)
    -> screening.screen_request_texts  (heuristic flags only, never blocks)
    -> policy.check                    (budgets, allowlists, local-only)
    -> routing.select_group            (strategy + capability + local-only)
    -> scheduler.select + checkout     (queue limits, least-loaded)
    -> recovery loop                   (attempt budget = max_inference_attempts)
    -> adapter call                    (ollama / openai_compatible /
                                        openai / grok / anthropic — real HTTP)
    -> validation.validate_response    (json_schema / tool_calls / text;
                                        tool calls need the declared capability
                                        and, when set, the policy allowlist)
    -> telemetry (metadata only; screened events carry reason codes, never content)
  <- result dict (with `screened`) or GatewayError (typed code, no traceback, no secrets)
```

## How a suspicious agent task flows

This is the Sentenial-X alignment wiring: the ecosystem's purpose is
stopping AI-agent cybersecurity hacks, and the flow below is the
concrete mechanism — not a slogan. The integration point with the
separate Sentenial-X agent codebase is descriptive only: this repo does
not import or copy its code, and the two codebases stay separate. A
future integration would feed this repo's screened/telemetry/provenance
records to that agent's gate as evidence; nothing here assumes it.

```
agent task
  -> 1. SCREEN (gateway service, heuristic)
        Flags prompt-injection-shaped input: instruction overrides,
        new-persona instructions, concealment requests, credential-
        exfiltration phrasing, fake role headers, bracketed role
        markers, reveal-system-prompt phrasing.
        Result: {flagged, reasons} — reason codes only, never content.
        Screening NEVER blocks a call by itself.
  -> 2. POLICY (gateway policy)
        Hard blocks, enforced before any adapter call:
        - invalid headers / shape (invalid_request)
        - policy violations: budget caps, group allowlists,
          local-only restriction (not_authorized / limit_exceeded)
        - no eligible deployment (no_eligible_deployment)
        - queue saturation (queue_full)
        - undeclared tool capability: a tool-call response to a
          request that did not declare tool_calls is refused
          (response_validation_failed)
        - tool call outside the policy allowlist, when one is set
          (response_validation_failed)
  -> 3. APPROVAL GATE (TaskAPI / orchestrator / dashboard)
        - A task whose result was screen-flagged is held by the API as
          awaiting_review: it is not delivered as completed until a
          reviewer releases or rejects it (API + dashboard actions).
        - A workflow step with requires_approval pauses in
          awaiting_approval until approved via API/dashboard.
        - A workflow with pause_on_flagged (opt-in) pauses after a
          flagged step; the next run() resumes it.
        Screening alone never auto-blocks: holding/pausing is always an
        explicit downstream decision, so a false-positive flag costs a
        review, not a silent drop.
  -> 4. TELEMETRY + PROVENANCE (metadata only)
        - Telemetry records routing, timings, outcome, error codes,
          and screened reason codes — never prompt/response content,
          regardless of persist_content.
        - Task records persist metadata always; content only when the
          task's privacy.persist_content is true (otherwise redacted).
        - Knowledge provenance records source + content hash per
          ingested document, so a grounded answer can be traced to its
          sources.
```

### Blocked vs merely flagged — the exact line

| Case | Outcome |
|---|---|
| Invalid headers, policy violation, undeclared tool capability, tool outside allowlist, queue limit, no eligible deployment | **Blocked**: typed GatewayError, no adapter call (or no delivery) |
| Backend missing/unreachable | **Failed cleanly**: `adapter_not_configured`, never fabricated output |
| Input screen flags (any reason code) | **Merely flagged**: call still runs; result carries `screened`; TaskAPI holds it for review; workflows pause only if configured to |
| Benign input, policy passes | Runs normally; telemetry records metadata only |

### What screening is not

Screening is keyword + structural heuristics with known false positives
and false negatives. It is not a perfect detector, not a verdict, and
not a substitute for policy enforcement or human review. A flag means
"route this for review". The absence of a flag means nothing about
safety.

## Package layout notes

- Tests are regular packages (`__init__.py` in every test directory,
  including `tests/gateway/`). Test files bootstrap the repo root onto
  `sys.path` so they work from any runner.
- Imports inside the repo are absolute (`core.model_gateway...`,
  `core.contracts...`) so modules work the same from tests, the API, the
  CLI, and the orchestrator.
- Tests never call a real remote backend. Adapter tests run against
  local protocol test servers under `tests/helpers/` (stdlib
  `http.server`, labeled test-only in their files) that speak the real
  Ollama / OpenAI-compatible protocols — so the adapter code under test
  is the real HTTP code and only the backend endpoint is local.
