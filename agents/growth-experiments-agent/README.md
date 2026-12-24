# Growth Experiments Agent

Experiment backlog, ICE scoring, hypothesis/results log, conversion-test
statistical significance, sample-size planning and a learnings register —
over experiment data **you supply** as CSV/JSON. Python 3.12, standard
library only; no connectors, no network, no analytics-platform claims.
Missing inputs are reported **unavailable**, never invented. Original
code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies the experiment
export** (from whatever A/B tool or spreadsheet). Bundled example data is
labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/growth-experiments-agent
python3 -m growthexp demo
python3 -m growthexp backlog  experiments.csv [--status idea|running|completed]
python3 -m growthexp results  experiments.csv [--alpha 0.05]
python3 -m growthexp learnings experiments.csv
python3 -m growthexp score --impact 8 --confidence 6 --ease 9
python3 -m growthexp significance --control-conv 120 --control-n 2000 --variant-conv 150 --variant-n 2000
python3 -m growthexp sample-size --baseline 0.10 --mde 0.10
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable items reported in-band),
**2** usage/input error with `error: ...` on stderr.

## Input schema

CSV/JSON rows; recognized columns: `id, name, hypothesis, impact,
confidence, ease, status, owner, metric, control_conversions,
control_visitors, variant_conversions, variant_visitors, result,
learning, decision`. A `# SYNTHETIC` comment line labels sample data in
every output. Coverage (field presence, missing fields) is reported first.

## Methods and limits

- **ICE** = mean(impact, confidence, ease), each supplied 1–10. A
  prioritization heuristic, not a prediction. Missing/out-of-range input
  → that experiment is listed unscored with the reason, never guessed.
- **Significance**: two-proportion z-test (pooled SE), two-tailed
  p-value, relative lift, difference CI (unpooled SE). Small expected
  cells (<5) are flagged — the normal approximation is unreliable there.
  Peeking/early stopping and multiple comparisons inflate false
  positives; the tool warns, it cannot police your process.
- **Sample size**: normal approximation, two-sided, equal split;
  estimate assuming a stable baseline.
- **Learnings** are quoted from supplied rows; blank learnings are
  listed, never written for you.

## LangChain tools

`growthexp/langchain_tools.py`: `experiment_backlog`,
`conversion_significance`, `required_sample_size`, `experiment_results`,
`learnings_register` — JSON strings, `@tool`-wrapped when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT.md` carries the honesty rules.

## Demo (synthetic)

`python3 -m growthexp demo` on `examples/synthetic_experiments.csv`
(**synthetic sample data**, rerun 2026-12-24): 6 experiments
(3 idea / 1 running / 2 completed); ICE ranking EXP-01 8.0 > EXP-05 6.67 >
EXP-02/EXP-04 6.33 > EXP-03 5.33, EXP-06 unscored (confidence missing,
not guessed). Significance: EXP-04 onboarding checklist 300/3000 vs
390/3000 = +30.0% relative lift, p=0.00027, significant; EXP-03
120/2000 vs 150/2000 = +25.0%, p=0.0587, not significant; EXP-05
p=0.606, not significant. Sample-size check: baseline 10%, +10% relative
MDE → 14,751 visitors/group. 14 tests, all passing.

## Honest limits / gates

- No A/B-platform, analytics or warehouse connectors are built or
  claimed; Erik supplies counts/exports.
- Frequentist z-test only: no Bayesian engine, no sequential testing,
  no CUPED/variance reduction, no segment breakdowns.
- ICE inputs are subjective; the ranking is only as honest as the scores.

## License

MIT — see LICENSE.
