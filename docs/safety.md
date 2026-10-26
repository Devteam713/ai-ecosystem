# Safety notes

- **No secrets in the repo.** `.env.example` is placeholders only. The
  OpenAI-compatible adapter reads its key from the environment at call
  time and never logs it, prints it, or includes it in errors.
- **Headers are not authorization.** See `docs/gateway.md`. Validation
  checks shape; `policy.py` decides what is allowed.
- **Telemetry is metadata only.** No prompt or response content is stored
  by telemetry, in memory or in JSONL, regardless of `persist_content`.
  Task records persist metadata always and content only when the task's
  `persist_content` is true.
- **Sandbox exception — stated, not hidden.** `tools/sandbox_runner.py`
  stays dry-run plan-only with NO subprocess execution of untrusted
  code. Executing agent-proposed code is itself the attack vector this
  system defends against, and real isolation would need working
  container isolation, which is unavailable here. The runner's real
  function is explicit: it produces a verified execution plan plus an
  allowlist-checked command a human can run, and `execute()` still
  raises. Do not work around it.
- **Workspace reader is root-confined.** `tools/workspace_reader.py`
  resolves symlinks and refuses any path outside its configured root.
- **Patch proposer proposes; application is human-approved.**
  `propose_patch` returns diff text and `apply_patch` applies a diff to
  text in memory (raising on mismatch); neither writes files. Applying a
  patch to disk is a separate, human-approved step.
- **Input screening is heuristic, not a detector.** It flags
  prompt-injection-shaped inputs with reason codes only (never content)
  and never blocks a gateway call by itself. False positives and false
  negatives are expected; a flag means "route for review", and the
  absence of a flag means nothing about safety. Policy enforcement and
  human review are the controls; screening is triage.
- **Tool calls are capability-gated.** A tool-call response to a
  request that did not declare the `tool_calls` capability is refused,
  and a call naming a tool outside the policy allowlist (when set) is
  refused. The gateway never executes tool calls itself.
- **Tests use local protocol servers.** Adapter tests run against
  stdlib `http.server` test servers under `tests/` speaking the real
  backend protocols — never a fake adapter in product code. Adversarial
  tests assert rejection of malformed inputs only; they never execute
  instructions contained in test data and never send data anywhere.
- **Model ids are operator-set.** Every deployment in
  `configs/models.yaml` carries a `model` field the operator must set
  to a model their backend actually serves; the placeholder value is
  not a real model, and no model is claimed to be installed anywhere.
- **Live backends untested.** Ollama and OpenAI-compatible behavior
  against real backends is reported as UNTESTED, not working.
