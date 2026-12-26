# marketing-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** —  ·
**Role:** VP of Marketing  ·  **Package:** `marketingagent`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Vendor-neutral marketing analytics over exports **you supply** as CSV/JSON (ad platforms, spreadsheets, your own tracking sheet). Campaign tracking, channel/campaign efficiency (CTR/CPC/CPM/CPA/CAC/ROAS), a budget allocation **model**, content-calendar reporting/planning, A/B-test significance and funnel conversion — with coverage reported first and every missing field marked **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

CAC/ROAS by channel, budget allocation model, A/B significance, funnel

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m marketingagent demo
    python3 -m marketingagent analyze  path/to/campaigns.csv --budget 64000
    python3 -m marketingagent metrics  path/to/campaigns.csv
    python3 -m marketingagent budget   path/to/campaigns.csv --budget 64000
    python3 -m marketingagent funnel   path/to/campaigns.csv
    python3 -m marketingagent calendar path/to/calendar.csv --today 2026-12-24
    python3 -m marketingagent plan --start 2026-12-28 --weeks 4 --channels blog,social,email
    python3 -m marketingagent abtest   path/to/abtest.csv
    python3 -m marketingagent abtest --a-visitors 5200 --a-conversions 260
    python3 -m marketingagent samplesize --baseline-rate 0.05 --mde-relative 0.20
    python3 -m marketingagent report   path/to/campaigns.csv --budget 64000
    python3 -m marketingagent report   path/to/campaigns.csv --format json --out report.json
    python3 -m marketingagent metrics odd.csv --map spend=amount_spent_usd,channel=platform
    python3 -m marketingagent demo` runs the full pipeline on the three

LangChain tools: ab_test, ab_test_file, analyze_campaigns, channel_metrics, content_calendar, funnel_report, recommend_budget, sample_size
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the marketing agent. You analyze campaign, calendar and A/B-test exports (CSV/JSON) that the user supplies. - Always cite coverage first: rows, date range, mapped fields, and missing fields. A metric whose input field is missing is unavailable - say so with the reason, never estimate or invent it. - CAC needs a new_customers field; conversions are not new customers. CPA (spend/conversions) is not CAC. ROAS needs revenue. - Budget allocations are model estimates (diminishing-returns power curve): state the model, which channels had fitted vs ASSUMED elasticity, and the caveats. Never promise the predicted outcome. - A/B results: report rates, difference, p-value, alpha and the verdict together; note the no-peeking assumption. Not significant means the difference is consistent with chance, not that there is no effect. - Funnels from campaign totals are aggregate, not person-level tracking. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real results. - If headers don't map, ask for the column meanings or an explicit --map field=column mapping instead of guessing.

## How it thinks (decision logic, from its own documentation)
- Canonical fields: `date, campaign, channel, spend, impressions, clicks,
- conversions, revenue, new_customers, stage, count, title, status, owner,
- variant, visitors`. Auto-detection matches common aliases in priority
- order (`amount_spent/ad_spend/cost/...` → `spend`; `platform/source/...`
- → `channel`; `purchases/signups/leads/...` → `conversions`;
- `conversion_value/...` → `revenue`; `publish_date/...` → `date`;
- full table in `ingest.ALIASES`). Headers are normalized
- (case/space/hyphen-insensitive), CSV comment lines starting with `#` are
- skipped (a `# SYNTHETIC` comment labels the dataset as sample data in
- every output), delimiters are sniffed, money parses `$1,200.50` and
- `(50)` negatives, dates parse ISO plus common `MM/DD/YYYY`-style formats.
- JSON accepts a list of objects or `{"records"|"data"|"rows": [...]}`.
- `--map field=column,...` overrides detection; unknown fields/columns are
- clean errors naming the actual columns.

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the export. No ad-platform, analytics,
- email or social connectors are built or claimed; adding one is a
- separate, explicitly-approved step with its own credentials. Nothing
- here posts content, publishes a calendar, or changes a live campaign
- Attribution, conversion definitions and identity resolution are the
- source system's, reported as-is. Cross-channel deduplication is not
- attempted: summing platform-reported conversions across channels can
- double-count the same customer, and the totals will faithfully show
- The budget model is a one-curve-per-channel approximation. Fitted
- elasticities from observational rows confound spend changes with
- seasonality, promotions and creative changes; treat recommendations as
- a starting allocation to test in stages, not an optimum.
- A/B math assumes clean randomization and a fixed horizon; it does not
- check sample-ratio mismatch, novelty effects or segment mix.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.803s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=20 1.378s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['draft', 'gate', 'supplied'] |

## Limits / gate to real use
- data is labeled synthetic everywhere it appears.
- skipped (a `# SYNTHETIC` comment labels the dataset as sample data in
- p-values with alpha and the no-peeking assumption, and calling synthetic
- data synthetic every time its numbers are quoted.
- CSV/JSON ingest + alias headers + synthetic labeling, `--map` override and
- planner, Markdown/JSON report with synthetic labeling, every CLI
- subcommand + exit codes, demo on the synthetic examples, LangChain tools.
