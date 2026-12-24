# SRE Reliability Agent

SLO/error-budget math, toil-log analysis, and reliability backlog
prioritization over metrics **you supply** as JSON. Python 3.12, standard
library only. **No telemetry collection** and no live system claims:
observed numbers are exactly what was supplied. Missing data is
**unavailable**, never invented. Original code, no vendor branding.

## Hard boundary (SRE rule)

- **No infra changes, restarts, or rollbacks without explicit
  authorization** — and this agent never performs them at all. It
  computes and ranks; humans decide and act.
- **No invented telemetry**: no metrics are collected, scraped, or
  estimated; a service with no observed data gets no SLO verdict.
- **Drafts/recommendations are approval-gated**: anything that would
  change infrastructure, freeze releases, or page people is a human
  decision, never executed here.

The gate to real numbers is explicit: **Erik supplies the metrics JSON**
(exported SLO counts, toil log, backlog scores). Bundled examples are
labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/sre-reliability-agent
python3 -m srerel demo
python3 -m srerel slo     slo.json
python3 -m srerel toil    toil.json
python3 -m srerel backlog backlog.json
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## What each command does (and its limits)

- **slo**: per service — target, observed %, allowed vs observed error %,
  burn rate (observed ÷ allowed error rate; >1 burns faster than the
  window allows), allowed downtime minutes in the window, and error
  budget remaining. Budget remaining in events needs supplied
  `total_events`/`good_events`; percent-of-budget can also come from
  `observed_pct` + `elapsed_fraction_of_window` (consumed = burn ×
  elapsed). With neither, remaining is unavailable (burn rate only).
  Statuses: `within_budget`, `within_budget_low_remaining` (<25% left),
  `burning_faster_than_budget`, `error_budget_exhausted`, `unavailable`.
- **toil**: hours/week per task (supplied directly, or supplied
  occurrences × minutes), ranked; total and annualized (×52, labeled)
  hours, automatable hours/share, hours by category, and share of team
  capacity only when capacity is supplied. Entries without hours are
  listed incomplete.
- **backlog**: `priority_score = impact/effort` on supplied 1–5 scores
  (labeled heuristic), quadrants (quick_win / major_project / fill_in /
  deprioritize), ties by higher impact then lower effort. Items missing
  or out-of-scale scores are unranked, never guessed.

## LangChain tools

`srerel/langchain_tools.py`: `slo_report`, `toil_analysis`,
`prioritize_backlog` — JSON strings, `@tool`-wrapped when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT.md` carries the boundary above.

## Demo (synthetic)

`python3 -m srerel demo` on the synthetic examples (**synthetic sample
data**): synthetic-checkout-api (99.9% target, 10M events) observed
99.85%, burn rate 1.5, error budget **exhausted** at −50% remaining
(−5,000 events), 43.2 allowed downtime minutes/30 days.
synthetic-search-api within budget, 40% remaining, burn 0.6.
synthetic-notifications (pct + elapsed) 60% remaining, burn 0.8.
synthetic-legacy-reports unavailable (no observed data). Toil: 15.5
hours/week total, 13.5 automatable, 9.69% of 160-hour capacity, 1
incomplete entry. Backlog: alert threshold tuning ranks first (3.0),
certificate rotation is the quick win (2.0), 1 item unranked.
13 tests, all passing.

## Honest limits / gates

- No Prometheus/Grafana/cloud-monitoring connector is built or claimed;
  adding one is a separate approved step.
- SLO math is only as honest as the supplied counts and window; the
  agent cannot verify how "good events" were defined upstream.
- Impact/effort scores are human judgments; the ranking heuristic does
  not validate them.

## License

MIT — see LICENSE.
