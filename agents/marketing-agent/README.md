# Marketing Agent

Vendor-neutral marketing analytics over exports **you supply** as CSV/JSON
(ad platforms, spreadsheets, your own tracking sheet). Campaign tracking,
channel/campaign efficiency (CTR/CPC/CPM/CPA/CAC/ROAS), a budget
allocation **model**, content-calendar reporting/planning, A/B-test
significance and funnel conversion — with coverage reported first and
every missing field marked **unavailable**, never invented. Python 3.12,
standard library only; no database, no connectors, no network. Original
code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies a CSV/JSON export**
(from an ad platform, a spreadsheet, wherever) and this computes on it.
Nothing here connects to Google/Meta/TikTok ads, analytics or email tools
or claims to, and nothing posts, publishes or spends. The bundled example
data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/marketing-agent
python3 -m marketingagent demo                                    # labeled synthetic sample
python3 -m marketingagent analyze  path/to/campaigns.csv --budget 64000
python3 -m marketingagent metrics  path/to/campaigns.csv          # tracking + efficiency
python3 -m marketingagent budget   path/to/campaigns.csv --budget 64000
python3 -m marketingagent funnel   path/to/campaigns.csv          # or a stage,count file
python3 -m marketingagent calendar path/to/calendar.csv --today 2026-12-24
python3 -m marketingagent plan --start 2026-12-28 --weeks 4 --channels blog,social,email
python3 -m marketingagent abtest   path/to/abtest.csv             # variant,visitors,conversions
python3 -m marketingagent abtest --a-visitors 5200 --a-conversions 260 \
                                 --b-visitors 5150 --b-conversions 309
python3 -m marketingagent samplesize --baseline-rate 0.05 --mde-relative 0.20
python3 -m marketingagent report   path/to/campaigns.csv --budget 64000   # Markdown
python3 -m marketingagent report   path/to/campaigns.csv --format json --out report.json
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m marketingagent metrics odd.csv --map spend=amount_spent_usd,channel=platform
python3 -m unittest discover -s tests -v                          # 20 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable metrics are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr.

## Architecture

```
CSV/JSON export ─▶ ingest.py    schema mapping (aliases + --map override),
                                typed parsing, coverage report
                   ├─ metrics.py   totals, CTR/CPC/CPM/CPA/CAC/ROAS by
                   │               channel & campaign, monthly trend,
                   │               data-quality warnings
                   ├─ budget.py    diminishing-returns allocation model
                   ├─ calendar.py  calendar report + empty-slot planner
                   ├─ abtest.py    two-proportion z-test + sample size
                   ├─ funnel.py    explicit stages or aggregate funnel
                   └─ report.py    analyze() assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  8 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
which canonical fields were mapped, which are missing, parse-error counts
and the date range. A metric whose inputs are absent returns
`{"value": null, "available": false, "reason": "..."}` — the agent is
instructed (SYSTEM_PROMPT.md) to quote that reason, not fill the gap.

## Schema mapping

Canonical fields: `date, campaign, channel, spend, impressions, clicks,
conversions, revenue, new_customers, stage, count, title, status, owner,
variant, visitors`. Auto-detection matches common aliases in priority
order (`amount_spent/ad_spend/cost/...` → `spend`; `platform/source/...`
→ `channel`; `purchases/signups/leads/...` → `conversions`;
`conversion_value/...` → `revenue`; `publish_date/...` → `date`;
full table in `ingest.ALIASES`). Headers are normalized
(case/space/hyphen-insensitive), CSV comment lines starting with `#` are
skipped (a `# SYNTHETIC` comment labels the dataset as sample data in
every output), delimiters are sniffed, money parses `$1,200.50` and
`(50)` negatives, dates parse ISO plus common `MM/DD/YYYY`-style formats.
JSON accepts a list of objects or `{"records"|"data"|"rows": [...]}`.
`--map field=column,...` overrides detection; unknown fields/columns are
clean errors naming the actual columns.

One loader serves campaign exports, stage files, calendars and A/B files;
coverage says which fields each file actually supplied, so a calendar file
honestly reports spend/revenue/etc. as missing.

Assumptions stated plainly: numeric fields are **row totals** for that
row's period (a weekly row's spend is the week's spend); attribution —
what counts as a conversion, which window, last-click vs modeled — is
whatever the source export used, reported as-is, never harmonized here.
Multi-currency exports must be normalized before ingest; currency is not
detected or converted.

## Metric definitions (and their limits)

All ratios are ratios of summed totals, never averages of row ratios.

| Metric | Definition | Needs |
|---|---|---|
| ctr_pct | clicks / impressions × 100 | clicks + impressions |
| cpc | spend / clicks | spend + clicks |
| cpm | spend / impressions × 1000 | spend + impressions |
| conversion_rate_pct | conversions / clicks × 100 | conversions + clicks |
| cpa | spend / conversions | spend + conversions |
| cac | spend / new_customers | spend + new_customers |
| roas | revenue / spend | revenue + spend |
| revenue_per_conversion | revenue / conversions | revenue + conversions |

**CAC is not CPA.** Conversions are not assumed to be new customers: with
no `new_customers` field, CAC is unavailable and CPA is reported under its
own name. Likewise ROAS without a revenue field is unavailable, not
proxied. Campaign tracking adds by-channel and by-campaign breakdowns
(totals, spend share %, same efficiency set), a monthly trend with
latest-vs-previous-observed-month change, and data-quality warnings
(clicks > impressions, conversions > clicks, negative spend) — warnings,
never silent corrections.

## Budget allocation (labeled model)

Model: each channel's outcome follows a diminishing-returns power curve
`outcome = a · spend^b`, 0 < b < 1, so marginal return
`b · outcome / spend` falls as spend rises. Outcome is revenue when
present (**marginal ROAS**); otherwise conversions (marginal conversions
per unit spend, ROAS explicitly unavailable); with neither, allocation is
unavailable.

- b is **fitted** by OLS on log(outcome) vs log(spend) when a channel has
  ≥3 rows with positive spend/outcome and the fitted slope lands in
  (0,1); otherwise b falls back to an **ASSUMED elasticity** (default
  0.7, `--elasticity`). Output states which happened, per channel.
- `a` is calibrated so the curve passes through the channel's observed
  totals — so predicted outcome at observed spend equals observed outcome
  by construction. That is calibration, not validation.
- Allocation starts every channel at `--min-share` (default 5%), then
  hands out the rest in small increments to the channel with the highest
  current marginal return, respecting `--max-share` (default 60%). This
  equalizes marginal returns subject to the bounds, under the model; a
  channel pinned at the cap keeps a higher marginal return, visibly.
- Warnings fire when the budget is outside 0.5–2× observed total spend
  (the budget should cover the same period length as the data) or a
  channel's recommended spend is outside 0.5–2× its observed spend
  (extrapolation — stage the change and re-measure).
- Predicted outcomes are `estimate: true` with caveats in-band: real
  response shifts with saturation, creative fatigue, seasonality, pricing
  and attribution; cross-channel assist effects are not modeled. Nothing
  here moves money or changes a live campaign.

## Content calendar

`calendar` reports on a supplied calendar (`date` + `title`, optional
`channel/status/owner/campaign`): items sorted by date, status counts,
per-channel cadence (items/week over the calendar's own span), upcoming
and overdue against a stated reference date (`--today`, default today;
overdue = past date and status not in published/done/posted/live/sent —
missing status counts as not published, stated in output), and the
longest gap with nothing scheduled inside the date range.

`plan` generates **empty draft slots** (date/weekday/channel, blank
title/owner) on chosen weekdays per channel for N weeks. It invents no
topics or copy and schedules/publishes nothing anywhere; filling and
publishing the slots is the user's step.

## A/B test significance

Two-proportion z-test, pooled SE, two-sided: per-variant rates, absolute
difference (percentage points) with an unpooled confidence interval at
the stated alpha, relative lift, z, p-value and verdict. From counts
(`abtest --a-visitors ...`) or a `variant,visitors,conversions` file
(exactly two variants; first seen = A/control; repeat rows summed).
`samplesize` plans visitors per variant for a baseline rate and relative
minimum detectable effect (normal approximation, equal allocation).

Assumptions in-band: independent visitors with one Bernoulli outcome
each, fixed sample size (**repeated peeking inflates false positives; no
sequential correction**), randomization quality not checked. Fewer than 5
conversions or non-conversions in a variant triggers an explicit
normal-approximation warning. "Not significant" means the difference is
consistent with chance at this sample size — not proof of no effect.

## Funnel report

Explicit `stage` + `count` data wins (first-appearance order, counts
summed per stage; a stage larger than its predecessor is flagged, never
reordered to look monotonic). Otherwise the funnel is built from campaign
aggregates — impressions → clicks → conversions → new_customers when
present — and labeled **aggregate totals, not person-level tracking**.
Stage-to-stage and from-first conversion plus drop-off are reported.
With neither source, unavailable.

## LangChain tools

`marketingagent/langchain_tools.py`: `analyze_campaigns(path, mapping,
budget)`, `channel_metrics(path, mapping)`,
`recommend_budget(path, budget, assumed_elasticity)`,
`funnel_report(path)`, `content_calendar(path, reference_date)`,
`ab_test(a_visitors, a_conversions, b_visitors, b_conversions, alpha)`,
`ab_test_file(path, alpha)`, `sample_size(baseline_rate, mde_relative,
alpha, power)` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage and
missing fields, never conflating CAC with CPA, labeling budget output as
a model estimate with fitted-vs-assumed elasticity, reporting A/B
p-values with alpha and the no-peeking assumption, and calling synthetic
data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m marketingagent demo` runs the full pipeline on the three
`examples/` files — **generated sample data (seed 42), not Erik's or any
real business's records** (see `examples/README.md`). Rerun 2026-12-24:

- Campaigns: 128 weekly rows, 2026-08-31..2026-12-14, 9/16 canonical
  fields mapped. Totals: spend 63,845.23, impressions 6,723,466, clicks
  80,249, conversions 2,631, revenue 212,802.05, new customers 1,584.
- Overall: CTR 1.1936%, CPC 0.80, CPM 9.50, conversion rate 3.2785%,
  CPA 24.27, CAC 40.31, ROAS 3.3331 — sample-data artifacts, quoted only
  to show the math runs.
- By channel: search spend 25,760.85 (40.35% share, CTR 3.9209%, CPC
  1.49, CAC 38.39, ROAS 3.5813); email ROAS 7.8468 on 6.49% of spend;
  social ROAS 2.6031; video ROAS 2.5807, CAC 52.18.
- Funnel (aggregate): impressions 6,723,466 → clicks 80,249 (1.19%) →
  conversions 2,631 (3.28% of clicks) → new customers 1,584 (60.21%);
  overall 0.02%.
- Budget model at 64,000 (same period length as the data; estimate):
  search 40.35% → 60.00% (pinned at the max-share cap, marginal ROAS
  2.9313 → 2.7264, fitted b=0.8185), email 6.49% → 20.03% (marginal
  3.8693 → 2.1834, b=0.4931), social 29.78% → 11.31%, video 23.38% →
  8.66%; predicted revenue 236,913.09 under the model, with
  extrapolation warnings for email/social/video. All four elasticities
  fitted from 32 rows each in the sample.
- Calendar (fixed demo reference date 2026-12-24): 16 items, 2.55/week;
  blog 0.95/week, social 0.80, email 0.64, video 0.16; 7 upcoming,
  2 overdue, longest gap 6 days (2026-12-22..2026-12-27).
- A/B example: A 5.0% (260/5200) vs B 6.0% (309/5150), +1.0pp, +20%
  relative, z=2.2317, p=0.025638, significant at alpha=0.05, 95% CI
  +0.1217..+1.8783pp. Sample-size planner: 5% baseline, 20% relative
  MDE, alpha 0.05, power 0.8 → 8,157 visitors per variant.

## Testing

20 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
CSV/JSON ingest + alias headers + synthetic labeling, `--map` override and
its errors, money parsing, hand-checked CTR/CPC/CPM/CPA/CAC/ROAS overall
and by channel/campaign, missing-field unavailability (CAC/ROAS never
invented, CPA not relabeled), data-quality warnings, budget allocation
summing to budget + bounds + extrapolation warnings + conversions-outcome
fallback + unavailable cases, A/B z/p/CI hand-checked + not-significant +
small-count warning + invalid inputs, sample-size planner, A/B from file,
aggregate and explicit funnels, calendar overdue/cadence/gap, slot
planner, Markdown/JSON report with synthetic labeling, every CLI
subcommand + exit codes, demo on the synthetic examples, LangChain tools.

## Honest limits / gates

- **Real data gate:** Erik supplies the export. No ad-platform, analytics,
  email or social connectors are built or claimed; adding one is a
  separate, explicitly-approved step with its own credentials. Nothing
  here posts content, publishes a calendar, or changes a live campaign
  or budget.
- Attribution, conversion definitions and identity resolution are the
  source system's, reported as-is. Cross-channel deduplication is not
  attempted: summing platform-reported conversions across channels can
  double-count the same customer, and the totals will faithfully show
  that double count.
- The budget model is a one-curve-per-channel approximation. Fitted
  elasticities from observational rows confound spend changes with
  seasonality, promotions and creative changes; treat recommendations as
  a starting allocation to test in stages, not an optimum.
- A/B math assumes clean randomization and a fixed horizon; it does not
  check sample-ratio mismatch, novelty effects or segment mix.
- Single-file, in-memory analysis: right-sized for exports up to roughly
  hundreds of thousands of rows, not a warehouse.

## License

MIT — see LICENSE.
