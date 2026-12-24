# Examples — SYNTHETIC sample data

All three files in this directory are **synthetic, generated sample data**
(deterministic, seed 42). They are **not Erik's data** and not any real
business's records. They exist so the demo and tests have something to
compute on; every number derived from them describes the sample only.

- `synthetic_campaigns.csv` — 16 weeks (2026-08-31..2026-12-14) of fake
  weekly campaign rows: 4 channels (search, social, video, email) ×
  2 campaigns, with date, campaign, channel, spend, impressions, clicks,
  conversions, revenue and new_customers. A diminishing-returns response
  is baked into the generator so the budget model's elasticity fit has
  something real (in the sample) to recover. The `# SYNTHETIC` header
  comment makes the tool label it `synthetic_sample: true` in coverage.
- `synthetic_calendar.csv` — 16 fake content-calendar items
  (2026-12-01..2027-01-13) across blog/social/email/video with
  published/sent/planned/draft/idea statuses, including two items that
  are overdue against the demo's fixed 2026-12-24 reference date.
- `synthetic_abtest.csv` — fake two-variant result (A 260/5200 = 5.0%,
  B 309/5150 = 6.0%) that comes out significant at alpha=0.05.

Run: `python3 -m marketingagent demo`
