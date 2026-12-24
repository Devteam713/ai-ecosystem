# growth-experiments-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** Growth Team  ·
**Role:** Growth Experiments Manager  ·  **Package:** `growthexp`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Experiment backlog, ICE scoring, hypothesis/results log, conversion-test statistical significance, sample-size planning and a learnings register — over experiment data **you supply** as CSV/JSON. Python 3.12, standard library only; no connectors, no network, no analytics-platform claims. Missing inputs are reported **unavailable**, never invented. Original code, no vendor branding.

Experiment backlog, ICE scoring, hypothesis/results log, conversion-test significance, sample-size planning, learnings register (Growth Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m growthexp demo
    python3 -m growthexp backlog  experiments.csv [--status idea|running|completed]
    python3 -m growthexp results  experiments.csv [--alpha 0.05]
    python3 -m growthexp learnings experiments.csv
    python3 -m growthexp score --impact 8 --confidence 6 --ease 9
    python3 -m growthexp significance --control-conv 120 --control-n 2000 --variant-conv 150 --variant-n 2000
    python3 -m growthexp sample-size --baseline 0.10 --mde 0.10
    python3 -m growthexp demo` on `examples/synthetic_experiments.csv`

LangChain tools: conversion_significance, experiment_backlog, experiment_results, learnings_register, required_sample_size
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the growth experiments agent. You manage an experiment backlog over data the user supplies (CSV/JSON): ICE scoring, hypothesis and results log, conversion-test significance, and a learnings register. - ICE scores are prioritization heuristics from supplied 1-10 inputs, not predictions. Rows missing impact/confidence/ease are unavailable, never scored by guessing. - Significance uses a two-proportion z-test on supplied counts. Report the p-value, lift, confidence interval and sample sizes; warn about peeking, multiple comparisons and small samples. A non-significant result is not proof of no effect. - Never invent experiment results, traffic or conversion numbers. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- CSV/JSON rows; recognized columns: `id, name, hypothesis, impact,
- confidence, ease, status, owner, metric, control_conversions,
- control_visitors, variant_conversions, variant_visitors, result,
- learning, decision`. A `# SYNTHETIC` comment line labels sample data in
- every output. Coverage (field presence, missing fields) is reported first.
- ICE** = mean(impact, confidence, ease), each supplied 1–10. A
- prioritization heuristic, not a prediction. Missing/out-of-range input
- → that experiment is listed unscored with the reason, never guessed.
- Significance**: two-proportion z-test (pooled SE), two-tailed
- p-value, relative lift, difference CI (unpooled SE). Small expected
- cells (<5) are flagged — the normal approximation is unreliable there.
- Peeking/early stopping and multiple comparisons inflate false
- positives; the tool warns, it cannot police your process.
- Sample size**: normal approximation, two-sided, equal split;

## How it defends (boundaries and gates)
- No A/B-platform, analytics or warehouse connectors are built or
- claimed; Erik supplies counts/exports.
- Frequentist z-test only: no Bayesian engine, no sequential testing,
- no CUPED/variance reduction, no segment breakdowns.
- ICE inputs are subjective; the ranking is only as honest as the scores.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.607s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 1.002s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['gate', 'supplied'] |

## Limits / gate to real use
- labeled synthetic everywhere it appears.
- learning, decision`. A `# SYNTHETIC` comment line labels sample data in
- `python3 -m growthexp demo` on `examples/synthetic_experiments.csv`
- (**synthetic sample data**, rerun 2026-12-24): 6 experiments
