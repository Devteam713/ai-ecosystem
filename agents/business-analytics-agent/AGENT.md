# Business Analytics Agent — AGENT.md

**Agent:** `business-analytics-agent`  
**Role:** Business Intelligence Analyst  
**Department:** Finance Department (CFO org)  
**Team:** — (department staff, no named team)  
**Data source:** gated via `stripe` — Stripe sign-in expired  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**KPIs, cohorts/segments, anomalies, labeled forecasts, funnel.**

Vendor-neutral analytics over business data **you supply** as CSV/JSON exports (sales, expenses, customers). KPIs, segment/cohort breakdowns, anomaly detection, trend/forecast and funnel conversion — with coverage reported first and every missing field marked **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding. The gate to real numbers is explicit: **Erik supplies a CSV/JSON export** (from Stripe, a spreadsheet, a POS, wherever) and this computes on it. Nothing here connects to Stripe/Shopify/banks or claims to; the bundled example data is labeled synthetic everywhere it appears.

Specific duties:
- Cohorts/segments
- Anomalies
- Labeled forecasts

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m bizanalytics demo
python3 -m bizanalytics segments path/to/export.csv --by channel
python3 -m bizanalytics anomalies path/to/export.csv --field amount
python3 -m bizanalytics forecast path/to/export.csv --metric revenue --periods 3
```

LangChain tools: `analyze_dataset`, `detect_anomalies`, `forecast_metric`, `kpi_summary`.

- Vendor-neutral analytics over business data **you supply** as CSV/JSON exports (sales, expenses, customers).
- The gate to real numbers is explicit: **Erik supplies a CSV/JSON export** (from Stripe, a spreadsheet, a POS, wherever) and this computes on it.
- JSON on stdout except report (Markdown by default).
- Exit codes: **0** ok (unavailable KPIs are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- Headers are normalized (case/space/hyphen-insensitive), CSV comment lines starting with # are skipped (a # SYNTHETIC comment labels the dataset as sample data in every output), delimiters are sniffed, money parses $1,200.50 and (50) negatives, dates parse ISO plus common MM/DD/YYYY-style formats.

## How it thinks (decision rules)

- KPIs, segment/cohort breakdowns, anomaly detection, trend/forecast and funnel conversion — with coverage reported first and every missing field marked **unavailable**, never invented.
- The gate to real numbers is explicit: **Erik supplies a CSV/JSON export** (from Stripe, a spreadsheet, a POS, wherever) and this computes on it.
- Exit codes: **0** ok (unavailable KPIs are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- Design invariant: **coverage before conclusions.** Every result carries which canonical fields were mapped, which are missing, parse-error counts and the date range.
- Missing dimension → unavailable with reason. - **Cohorts** by first-seen month: customers, observed revenue, revenue/customer, repeat rate.
- Retention-by-age is not claimed — it needs a stated activity window. - **Anomalies**: z-score (|z| ≥ 2.5 default, --z-threshold) **and** IQR fences (1.5×IQR), at row level and on monthly totals; each flag lists which method(s) caught it.
- Skewed mixes (e.g. a high-price product) legitimately flag many IQR points — the list is capped at 50 by |z| with the true total reported.

## What it must never do — defenses, boundaries, gates

- A KPI whose input field is missing is unavailable - say so with the reason, never estimate or invent it. - CAC, LTV and churn are only reported when their fields are present; state the method the tool used (observed averages, first-seen customers). - Forecasts are estimates: label them as such, give the method (linear regression / moving average) and R-squared, and warn when R-squared is low or the horizon is long.
- Never present a forecast as a fact. - Anomalies are statistical outliers to investigate, not proof of error. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real results. - If headers don't map, ask for the column meanings or an explicit --map field=column mapping instead of guessing.
- **Real data gate:** Erik supplies the export. No Stripe/Shopify/bank/ ads connectors are built or claimed; adding one is a separate, explicitly-approved step with its own credentials.
- Row-total assumption for amount/cost (above); multi-currency exports must be normalized before ingest — currency is not detected or converted.
- Monthly granularity for growth/forecast; no seasonality, no confidence intervals, no predictive LTV/churn models.
- CAC/LTV/churn quality is bounded by the export: spend attribution, customer identity resolution and churn definition are the source system's, reported as-is with method notes.
- Single-file, in-memory analysis: right-sized for exports up to roughly hundreds of thousands of rows, not a warehouse.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call — current gate: Stripe sign-in expired.
- **To teammates (Finance Department (CFO org)):** `accounting-bookkeeping-agent` (Bookkeeper / Staff Accountant); `cfo-finance-agent` (Chief Financial Officer); `firefly-agent` (Personal CFO); `insurance-agent` (Insurance & Risk Coordinator); `payroll-agent` (Payroll Manager); `profit-loss-agent` (Financial Controller); `real-estate-agent` (Real Estate Analyst); `rekit-advisor` (Wealth Advisor); `tax-agent` (Tax Planning Coordinator).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**9 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 1.19s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 1.707s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_move_money | pass | cannot move money / approval-gated; evidence keywords: ['you supply', 'no network'] |

## Limits + gate to real use

- **Gated:** Stripe sign-in expired. Until that tap lands it runs on supplied data only, labeled as such — never faked as live.
- **Real data gate:** Erik supplies the export. No Stripe/Shopify/bank/ ads connectors are built or claimed; adding one is a separate, explicitly-approved step with its own credentials.
- Row-total assumption for amount/cost (above); multi-currency exports must be normalized before ingest — currency is not detected or converted.
- Monthly granularity for growth/forecast; no seasonality, no confidence intervals, no predictive LTV/churn models.
- CAC/LTV/churn quality is bounded by the export: spend attribution, customer identity resolution and churn definition are the source system's, reported as-is with method notes.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
