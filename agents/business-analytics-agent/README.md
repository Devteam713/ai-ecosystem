# Business Analytics Agent

Vendor-neutral analytics over business data **you supply** as CSV/JSON
exports (sales, expenses, customers). KPIs, segment/cohort breakdowns,
anomaly detection, trend/forecast and funnel conversion — with coverage
reported first and every missing field marked **unavailable**, never
invented. Python 3.12, standard library only; no database, no connectors,
no network. Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies a CSV/JSON export**
(from Stripe, a spreadsheet, a POS, wherever) and this computes on it.
Nothing here connects to Stripe/Shopify/banks or claims to; the bundled
example data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/business-analytics-agent
python3 -m bizanalytics demo                                   # labeled synthetic sample
python3 -m bizanalytics analyze  path/to/export.csv            # everything, JSON
python3 -m bizanalytics kpis     path/to/export.csv
python3 -m bizanalytics segments path/to/export.csv --by channel
python3 -m bizanalytics anomalies path/to/export.csv --field amount
python3 -m bizanalytics forecast path/to/export.csv --metric revenue --periods 3
python3 -m bizanalytics funnel   path/to/stages.csv
python3 -m bizanalytics report   path/to/export.csv            # Markdown
python3 -m bizanalytics report   path/to/export.csv --format json --out report.json
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m bizanalytics kpis odd.csv --map amount=total_usd,date=when,customer_id=buyer
python3 -m unittest discover -s tests -v                       # 15 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable KPIs are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr.

## Architecture

```
CSV/JSON export ─▶ ingest.py    schema mapping (aliases + --map override),
                                typed parsing, coverage report
                   ├─ kpis.py       revenue, MoM/YoY, margin, CAC/LTV, churn
                   ├─ segments.py   month/product/channel + first-seen cohorts
                   ├─ anomalies.py  z-score + IQR, row level & monthly totals
                   ├─ forecast.py   OLS regression + moving average (estimate)
                   ├─ funnel.py     stage conversion (explicit stage data only)
                   └─ report.py     analyze() assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
which canonical fields were mapped, which are missing, parse-error counts
and the date range. A KPI whose inputs are absent returns
`{"value": null, "available": false, "reason": "..."}` — the agent is
instructed (SYSTEM_PROMPT.md) to quote that reason, not fill the gap.

## Schema mapping

Canonical fields: `date, amount, cost, customer_id, product, channel,
quantity, stage, marketing_spend, churned`. Auto-detection matches common
aliases in priority order (`revenue/gross_revenue/order_total/...` →
`amount`; `cogs/expense/...` → `cost`; `buyer_id/email/...` →
`customer_id`; `ad_spend/...` → `marketing_spend`; `cancelled/...` →
`churned`; full table in `ingest.ALIASES`). Headers are normalized
(case/space/hyphen-insensitive), CSV comment lines starting with `#` are
skipped (a `# SYNTHETIC` comment labels the dataset as sample data in
every output), delimiters are sniffed, money parses `$1,200.50` and
`(50)` negatives, dates parse ISO plus common `MM/DD/YYYY`-style formats.
JSON accepts a list of objects or `{"records"|"data"|"rows": [...]}`.
`--map field=column,...` overrides detection; unknown fields/columns are
clean errors naming the actual columns.

Assumption stated plainly: `amount`/`cost` are **row totals**, not unit
prices. If an export has unit price × quantity, map a computed total
column instead.

## KPI definitions (and their limits)

| KPI | Definition | Needs |
|---|---|---|
| total_revenue, avg_order_value | sum / mean of `amount` | amount |
| gross_profit, gross_margin_pct | revenue − cost; profit / revenue | amount + cost |
| mom_growth_pct | latest month vs previous observed month (base month named) | date + amount, ≥2 months |
| yoy_growth_pct | latest month vs same month prior year (exact month required) | date + amount |
| cac | total `marketing_spend` / customers **first seen** in this dataset | marketing_spend + customer_id + date |
| ltv | observed revenue / unique customers (historical average, **not** a predictive lifetime model); `ltv_gross_profit` when cost present | amount + customer_id |
| ltv_cac_ratio | ltv / cac | both above |
| churn_rate_pct | churned customers / unique customers, from an explicit `churned/cancelled` field only | churned |
| repeat_customer_rate_pct | customers with >1 row / unique customers | customer_id |

Honest caveats baked into output: CAC's first-seen denominator
left-censors customers acquired before the data window (they count as
new, biasing CAC down on short windows); inactivity is **not** counted as
churn without a stated definition; LTV is what customers have paid so
far in the window, not what they will pay.

## Segments, cohorts, anomalies, forecast, funnel

- **Segments** by month/product/channel: revenue, share %, transactions,
  avg order value, quantity, unique customers, gross margin when cost is
  present. Missing dimension → unavailable with reason.
- **Cohorts** by first-seen month: customers, observed revenue,
  revenue/customer, repeat rate. Retention-by-age is not claimed — it
  needs a stated activity window.
- **Anomalies**: z-score (|z| ≥ 2.5 default, `--z-threshold`) **and** IQR
  fences (1.5×IQR), at row level and on monthly totals; each flag lists
  which method(s) caught it. Needs ≥4 points. Skewed mixes (e.g. a
  high-price product) legitimately flag many IQR points — the list is
  capped at 50 by |z| with the true total reported. An anomaly is a
  prompt to investigate, not proof of error or fraud.
- **Forecast**: OLS linear regression on monthly totals + moving-average
  (default 3-month, flat) projection, `--periods` ahead. Every point is
  `"estimate": true` with method and **R²**; no seasonality model, no
  confidence interval, and a negative extrapolation is flagged as model
  breakdown rather than silently clipped. Needs ≥3 months.
- **Funnel**: explicit `stage` column only (one row per person/event per
  stage); unique customers per stage when `customer_id` exists, else row
  counts, basis stated. Known stage names order canonically
  (visit→signup→trial→purchase…), unknown stages keep first-appearance
  order. No stage column → unavailable, stages are never inferred.

## LangChain tools

`bizanalytics/langchain_tools.py`: `analyze_dataset(path, mapping="")`,
`kpi_summary(path, mapping="")`, `forecast_metric(path, metric, periods)`,
`detect_anomalies(path, field)` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage and
missing fields, labeling forecasts as estimates with method + R², and
calling synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m bizanalytics demo` runs the full pipeline on
`examples/synthetic_sales.csv` + `examples/synthetic_funnel.csv` —
**generated sample data (seed 42), not Erik's or any real business's
records** (see `examples/README.md`). Rerun 2026-12-24:

- 717 rows, 2025-01-01..2026-06-28, 9/10 canonical fields mapped
  (`stage` missing on the sales file → funnel unavailable there, honestly)
- Total revenue **180,218.00**, gross margin **44.99%**, 230 unique customers
- MoM (2026-06 vs 2026-05) **+0.65%**; YoY (vs 2025-06) **+101.95%**
- CAC **17.13**, LTV **783.56**, LTV:CAC **45.74**, churn **11.74%**
  (27/230) — sample-data artifacts, quoted only to show the math runs
- Top product Service Pack 110,416.78 (61.27% share); top channel
  partner 69,054.43
- Anomalies: monthly 2026-03 (22,972.41, z=2.982, both methods — the
  deliberate outlier order); row level 73 flagged, top is that order
  (9,500.00, z=23.541)
- Forecast (estimate): slope +658.88/month, R²=0.6185; 2026-07 linear
  16,271.43 vs moving-average 13,100.51
- Funnel example: visit 200 → signup 120 (60%) → trial 70 (58.33%) →
  purchase 38 (54.29%); overall **19.0%**

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
CSV/JSON ingest + alias headers + synthetic labeling, `--map` override and
its errors, money parsing, revenue/margin/MoM/YoY math on hand-checked
fixtures, CAC/LTV/churn when fields present, missing-field unavailability
(never invented), segments + cohorts, anomaly outlier caught by both
methods + small-n refusal, regression slope/R² + estimate labeling +
short-history refusal, funnel conversion + missing-stage refusal,
Markdown/JSON report, every CLI subcommand + exit codes, demo on the
synthetic examples, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the export. No Stripe/Shopify/bank/
  ads connectors are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- Row-total assumption for amount/cost (above); multi-currency exports
  must be normalized before ingest — currency is not detected or converted.
- Monthly granularity for growth/forecast; no seasonality, no confidence
  intervals, no predictive LTV/churn models.
- CAC/LTV/churn quality is bounded by the export: spend attribution,
  customer identity resolution and churn definition are the source
  system's, reported as-is with method notes.
- Single-file, in-memory analysis: right-sized for exports up to roughly
  hundreds of thousands of rows, not a warehouse.

## License

MIT — see LICENSE.
