# Examples — SYNTHETIC sample data

`synthetic_deals.csv` (24 deals) and `synthetic_activities.csv`
(14 activities) are **generated sample data, not Erik's or any real
business's CRM records**. Company/contact names are invented,
emails are `@example.com`, and one activity (D99) deliberately
references a deal that is not in the deals file so the unknown-id
count is visible. The `# SYNTHETIC` first line makes every tool
output label the data synthetic.

The demo pins `--as-of 2026-12-24` so follow-up/stale/recency
numbers are reproducible.
