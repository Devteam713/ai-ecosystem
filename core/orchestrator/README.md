# Orchestrator

Workflow state machine (`workflow.py`) that calls the gateway service.

- Steps run in order. A step's `run_if` branches on a previous step's
  output: `{"step": "<id>", "equals": <value>}` or `{"step": "<id>",
  "contains": "<substring>"}`. A condition that does not hold (or a
  missing prior output) skips the step, recorded as `skipped`.
- A step with `requires_approval=True` pauses the workflow in
  `awaiting_approval` until `approve(step_id)` is called and `run()`
  is invoked again. `reject()` ends the workflow as `rejected`.
- A failed step stops the workflow (`on_failure="stop"`, the default)
  or jumps forward to a named recovery step (`on_failure="<step_id>"`).
  Jumps only go forward, so a workflow cannot loop.
- `pause_on_flagged=True` (opt-in, per workflow or per step) pauses
  after a step whose gateway result was flagged by the input screen;
  the next `run()` resumes. Screening flags alone never block — the
  pause is an explicit operator choice.
- `to_dict()` / `from_dict()` serialize workflow state so the
  dashboard can persist and resume workflows through the same gates.

Deterministic: no parallelism, no wall-clock decisions, and no retries
beyond the gateway's own attempt budget.
