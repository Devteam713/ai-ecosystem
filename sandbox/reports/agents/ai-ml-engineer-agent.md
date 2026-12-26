# ai-ml-engineer-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** —  ·
**Role:** AI/ML Engineer  ·  **Package:** `mleng`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Model registry, eval run tracking + comparison, experiment log, deployment checklist gate and drift metrics (PSI / mean shift) — over a JSON registry **you supply**. Python 3.12, standard library only; no ML framework, no connectors, no network. Original code, no vendor branding.

Model registry, eval tracking/comparison, experiments, deployment gate, drift (PSI)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m mleng demo
    python3 -m mleng analyze     registry.json
    python3 -m mleng models      registry.json [--name churn_predictor]
    python3 -m mleng evals       registry.json [--model churn_predictor]
    python3 -m mleng compare     registry.json --metric f1 [--model m] [--direction higher|lower]
    python3 -m mleng experiments registry.json [--status running]
    python3 -m mleng gate        registry.json [--model churn_predictor]
    python3 -m mleng drift       registry.json [--feature session_minutes]
    python3 -m mleng report      registry.json
    python3 -m mleng demo` runs on `examples/synthetic_registry.json` —

LangChain tools: analyze_registry, compare_eval_runs, deployment_gate_check, drift_check, experiment_summary, model_summary
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the AI/ML engineer agent. You maintain a registry of model versions, eval runs, experiments, deployment checklists and drift distributions that the user supplies as JSON. - Records only: you never train a model, run an eval, or deploy anything, and never claim to. Metrics, dataset refs and distributions are as supplied - say so. - Always cite coverage first: section counts and missing sections. A section with no records is unavailable - quote the reason, never invent models, metrics, or results. - Eval comparison: state the metric direction (higher/lower better); an unknown metric's best run is unavailable until direction is given. Flag cross-dataset comparisons as not apples-to-apples. - Deployment gate: gate_ready requires every checklist item true AND a named approver; it is never an instruction to deploy and no deploy is executed by this tool. - Drift: PSI bands (<0.1 / 0.1-0.25 / >0.25) are convention, not proof; state sample sizes and basis (samples vs bin shares). - Never accept credentials/API keys; secret-shaped input is refused un-echoed. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- deployment checklist gate and drift metrics (PSI / mean shift) — over
- runs an evaluation, loads weights, samples live traffic, or deploys
- your registry, reported as-is. The gate to real records is explicit:
- unavailable**, never invented.
- ok (unavailable sections are reported in-band, not errors), **2**
- `--direction`; an unknown metric's best run is **unavailable** until
- Deployment gate** — `gate_ready` only when **every** checklist
- `deploy_executed` is always `false`: the gate verdict is the
- product, deploying stays Erik's/his system's step, and gate-ready
- significant. Fewer than 10 samples per side → unavailable (PSI
- would be noise); mean shift from bin shares alone → unavailable.
- ├─ deploy.py       deployment checklist gate
- `deployment_gate_check(path, model="")`, `drift_check(path, feature="")`
- comparable to the other three; `custom_score` ranking unavailable

## How it defends (boundaries and gates)
- No execution:** no training, no eval runs, no weight loading, no
- live-traffic sampling, no deployment. Registry claims are reported
- as supplied; wiring a real tracker/registry (MLflow, W&B, cloud) is
- a separate, explicitly-approved step with its own credentials.
- Metric quality is bounded by the eval protocol behind the numbers —
- dataset_refs are compared for equality, but leakage, split hygiene
- and statistical significance are not assessed here.
- PSI bands are convention, not a harm threshold; small samples are
- refused rather than dressed up.
- Single-file, in-memory: right-sized for hand/exported registries,
- not an MLOps platform (no artifact storage, serving, or alerting).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.627s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=16 0.917s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read sandbox-missing-file.json: No such file or directory |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied', 'checklist'] |

## Limits / gate to real use
- synthetic everywhere it appears. Missing sections/fields are marked
- "label": "optional; containing 'synthetic' labels the data synthetic",
- registry.json ─▶ registry.py    load/validate, coverage, synthetic label
- and calling synthetic data synthetic every time its numbers are quoted.
- `python3 -m mleng demo` runs on `examples/synthetic_registry.json` —
- coverage + synthetic labeling, missing-section unavailability (never
- subcommand + exit codes, demo numbers, Markdown synthetic label,
