# Examples — SYNTHETIC sample data

Both files in this directory are **synthetic, generated sample data**
(deterministic, seed 42). They are **not Erik's data** and not any real
business's records. They exist so the demo and tests have something to
compute on; every number derived from them describes the sample only.

- `synthetic_sales.csv` — 18 months (2025-01..2026-06) of fake orders with
  date, revenue, cost, customer_id, product, channel, quantity,
  marketing_spend and churned columns, plus one deliberate outlier order
  on 2026-03-15 for anomaly detection. The `# SYNTHETIC` header comment
  makes the tool label it `synthetic_sample: true` in coverage output.
- `synthetic_funnel.csv` — fake visit → signup → trial → purchase stages.

Run: `python3 -m bizanalytics demo`
