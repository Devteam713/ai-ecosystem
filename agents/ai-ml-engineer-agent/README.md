# AI/ML Engineer Agent

Model registry, eval run tracking + comparison, experiment log,
deployment checklist gate and drift metrics (PSI / mean shift) — over
a JSON registry **you supply**. Python 3.12, standard library only; no
ML framework, no connectors, no network. Original code, no vendor
branding.

**Records only — no training claims.** Nothing here trains a model,
runs an evaluation, loads weights, samples live traffic, or deploys
anything. Metrics, dataset refs and distributions are as supplied in
your registry, reported as-is. The gate to real records is explicit:
**Erik supplies the registry JSON**; the bundled example is labeled
synthetic everywhere it appears. Missing sections/fields are marked
**unavailable**, never invented.

## Quick start

```bash
cd ~/workspace/ai-ml-engineer-agent
python3 -m mleng demo                                # labeled synthetic sample
python3 -m mleng analyze     registry.json           # coverage + all sections
python3 -m mleng models      registry.json [--name churn_predictor]
python3 -m mleng evals       registry.json [--model churn_predictor]
python3 -m mleng compare     registry.json --metric f1 [--model m] [--direction higher|lower]
python3 -m mleng experiments registry.json [--status running]
python3 -m mleng gate        registry.json [--model churn_predictor]
python3 -m mleng drift       registry.json [--feature session_minutes]
python3 -m mleng report      registry.json           # Markdown (--format json, --out f)
python3 -m unittest discover -s tests -v             # 16 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable sections are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Registry format

All sections optional; absent/empty → that section reports
`{"available": false, "value": null, "reason": "..."}`.

```json
{
  "label": "optional; containing 'synthetic' labels the data synthetic",
  "models":      [{"name","version","status":"draft|staging|production|archived",
                   "metrics":{...},"dataset_ref","framework","created_at","owner"}],
  "eval_runs":   [{"id","model","version","dataset_ref","metrics":{...},"at","notes"}],
  "experiments": [{"id","name","hypothesis","status","model_ref","result","at"}],
  "deployments": [{"model","version","environment",
                   "checklist":{"tests_passed":true,...},"approver","approved_at"}],
  "drift":       [{"feature","reference":[numbers],"current":[numbers]}
                  | {"feature","reference_bins":[shares],"current_bins":[shares]}]
}
```

API keys/credentials never belong in the registry. Secret-shaped
input (`sk-`/`ghp_`/AWS keys, `api_key`/`password` fields, private
keys, seed phrases, connection strings with passwords) is **refused
before parsing and never echoed** (exit 2).

## What each section computes

- **Models** — versions with metrics/dataset refs/status, status
  counts, production versions, latest per model by `created_at`,
  incomplete records (missing version/status/dataset_ref/metrics)
  flagged; unrecognized statuses labeled, not coerced.
- **Eval runs** — the log as supplied, incomplete records flagged.
- **Compare** — per-metric values sorted by direction, deltas vs the
  best run, best run named. Direction from a known-metric table
  (accuracy/f1/auc/… higher; loss/rmse/latency/… lower) or
  `--direction`; an unknown metric's best run is **unavailable** until
  direction is given, never guessed. Runs spanning multiple
  `dataset_ref`s carry a cross-dataset warning (not apples-to-apples);
  runs lacking the metric are listed, not dropped silently.
- **Experiments** — status counts, experiments without a recorded
  result, incomplete records (missing hypothesis/status) flagged.
- **Deployment gate** — `gate_ready` only when **every** checklist
  item is `true` **and** a named (non-blank) approver is present.
  Blockers are listed; expected items (`tests_passed`,
  `eval_reviewed`, `rollback_plan`, `monitoring_ready`,
  `data_checks_passed`) missing from the checklist are reported.
  `deploy_executed` is always `false`: the gate verdict is the
  product, deploying stays Erik's/his system's step, and gate-ready
  is not an instruction to deploy.
- **Drift** — PSI = Σ(cur% − ref%)·ln(cur%/ref%) (zero shares floored
  at 1e-4, stated) from supplied bin shares or raw samples binned on
  reference quantiles (deciles at n≥100); mean shift raw and in
  reference-std units for samples. Bands are the common convention,
  labeled as convention: <0.1 stable, 0.1–0.25 moderate, >0.25
  significant. Fewer than 10 samples per side → unavailable (PSI
  would be noise); mean shift from bin shares alone → unavailable.

## Architecture

```
registry.json ─▶ registry.py    load/validate, coverage, synthetic label
                 ├─ models.py       model registry
                 ├─ evals.py        eval log + comparison/deltas/best
                 ├─ experiments.py  experiment log
                 ├─ deploy.py       deployment checklist gate
                 ├─ drift.py        PSI + mean shift
                 ├─ report.py       analyze() assembly + Markdown
                 └─ safety.py       secret-shape refusal (un-echoed)
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  6 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md   fleet feedback hook (Agent Learning Core)
```

## LangChain tools

`mleng/langchain_tools.py`: `analyze_registry(path)`,
`model_summary(path, name="")`,
`compare_eval_runs(path, metric, model="", direction="")`,
`experiment_summary(path, status="")`,
`deployment_gate_check(path, model="")`, `drift_check(path, feature="")`
— JSON strings, wrapped with `@tool` when `langchain_core` is
importable, plain functions otherwise. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) requires citing coverage, never claiming training/
eval/deploy execution, stating metric direction and PSI convention,
and calling synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m mleng demo` runs on `examples/synthetic_registry.json` —
**generated sample data (drift samples seed 42), not Erik's or any
real system's model records** (see `examples/README.md`). Run
2026-12-24:

- 4 model records (archived/production/staging/draft ×1),
  production = `churn_predictor@2.0.0`; draft `ticket_router` flagged
  incomplete (no metrics/dataset_ref)
- 4 eval runs. f1 best = `eval-003` (0.81); latency_p95_ms best
  (lower) = `eval-001` (42); accuracy best = `eval-004` (0.89) **with
  cross-dataset warning** — it ran on the older holdout, so it is not
  comparable to the other three; `custom_score` ranking unavailable
  (unknown direction)
- Experiments: 1 completed / 1 running / 1 planned; 2 without result
- Gate: `2.0.0` gate-ready (full checklist + named approver);
  `2.1.0-rc1` blocked — `rollback_plan` false, `data_checks_passed`
  missing, no named approver. No deploy executed either way.
- Drift: `session_minutes` PSI **0.4305** (significant, convention),
  mean shift +5.49; `account_age_days` PSI 0.0519 (stable);
  `plan_tier` bin-shares PSI 0.0649 (stable); `tiny_feature`
  unavailable (3 samples/side)

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
coverage + synthetic labeling, missing-section unavailability (never
invented), model status/latest/incomplete, bad-shape clean errors,
compare higher/lower direction with hand-checked deltas, cross-dataset
warning, unknown-metric direction unavailable + override, missing
metric, experiment log, gate ready/blocked incl. blank-approver
rejection, PSI on identical (0.0) and flipped bins, sample mean shift,
tiny-sample unavailability, secret refusal un-echoed, every CLI
subcommand + exit codes, demo numbers, Markdown synthetic label,
LangChain tools as plain functions.

## Honest limits / gates

- **No execution:** no training, no eval runs, no weight loading, no
  live-traffic sampling, no deployment. Registry claims are reported
  as supplied; wiring a real tracker/registry (MLflow, W&B, cloud) is
  a separate, explicitly-approved step with its own credentials.
- Metric quality is bounded by the eval protocol behind the numbers —
  dataset_refs are compared for equality, but leakage, split hygiene
  and statistical significance are not assessed here.
- PSI bands are convention, not a harm threshold; small samples are
  refused rather than dressed up.
- Single-file, in-memory: right-sized for hand/exported registries,
  not an MLOps platform (no artifact storage, serving, or alerting).

## License

MIT — see LICENSE.
