# Dashboard

Live dashboard backed by the shared store (`core/store`). Run it with:

```
python3 -m apps.dashboard.server --port 8000
```

It renders live tasks, workflows, events, and telemetry from the shared
data directory (override with `--data-dir` or `AI_ECOSYSTEM_DATA_DIR`).
An empty store renders empty tables — there are no hardcoded demo rows.
The index labels its source data directory, the latest event/telemetry
timestamp, and the submitting agent per task, and notes that local test
backends report model ids beginning with "test-". The Tasks table also
carries a Source column per row so real and test data are never mixed
up at a glance: TEST when the model id begins with "test-" (a local
test backend ran the task), LIVE when a real backend reported a
deployment id, and unknown when no model was reported (for example a
task that failed before any backend ran). A store file that
cannot be read renders a clean "Dashboard data unavailable" page instead
of stale data or a dropped connection.

Actions:

- Task detail pages offer Release/Reject for tasks held as
  `awaiting_review` (screen-flagged tasks awaiting a reviewer).
- Workflow detail pages offer Approve & resume / Reject for workflows
  in `awaiting_approval`. Approval resumes the workflow through the
  orchestrator's real approval gates and saves the new state.

Local-only: the server binds to 127.0.0.1 with no authentication. Do
not expose the port beyond localhost.
