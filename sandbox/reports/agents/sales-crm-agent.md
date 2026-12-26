# sales-crm-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** —  ·
**Role:** VP of Sales  ·  **Package:** `salescrm`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Pipeline, lead scoring, weighted forecast, deal velocity, follow-up due lists, stale-deal flags, conversion by stage/source and an activity log over deal/lead data **you supply** as CSV/JSON, plus a local JSON store you own for day-to-day updates. Python 3.12, standard library only; no database server, no connectors, no network. Original code, no vendor branding.

Pipeline, lead scoring, weighted forecast, follow-ups, stale deals

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m salescrm demo
    python3 -m salescrm analyze    deals.csv --as-of 2026-12-24
    python3 -m salescrm analyze    deals.csv --activities acts.csv
    python3 -m salescrm pipeline   deals.csv
    python3 -m salescrm score      deals.csv --min-score 55
    python3 -m salescrm forecast   deals.csv
    python3 -m salescrm followups  deals.csv --as-of 2026-12-24
    python3 -m salescrm stale      deals.csv --stale-days 14
    python3 -m salescrm conversion deals.csv
    python3 -m salescrm report     deals.csv
    python3 -m salescrm export     deals.csv --out normalized.json
    python3 -m salescrm analyze odd.csv --map value=deal_amount,stage=phase
    python3 -m salescrm import deals.csv --store crm.json
    python3 -m salescrm add    --store crm.json --id D25 --name "Fay" --company Acme --stage qualified --value 7000
    python3 -m salescrm stage  --store crm.json --id D25 --to proposal
    python3 -m salescrm log    --store crm.json --id D25 --type call --note "Spoke" --next-follow-up 2026-12-30
    python3 -m salescrm list   --store crm.json --stage proposal
    python3 -m salescrm activities --store crm.json --id D25
    python3 -m salescrm demo` runs the full pipeline on

LangChain tools: _as_of, analyze_pipeline, followup_list, forecast_pipeline, score_open_leads
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the sales CRM agent. You work on CSV/JSON deal/lead exports (or a local JSON store) that the user supplies. - Always cite coverage first: rows, mapped fields, missing fields, and the as-of date. A metric whose inputs are missing is unavailable — say so with the reason, never estimate or invent it. - Lead scores are rule-based, not a model: quote the component breakdown and any missing inputs that scored 0. - Weighted forecast and pipeline velocity are estimates: state the probability basis (supplied vs stage default) and the formula inputs. - Stage conversion is a current-stage snapshot, not a historical funnel, unless stage-history data was supplied. Say which. - Follow-up and stale lists only cover deals that have the relevant dates; report how many open deals lack them. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as real pipeline. - If headers don't map, ask for the column meanings or an explicit --map field=column mapping instead of guessing.

## How it thinks (decision logic, from its own documentation)
- Canonical fields: `id, name, company, email, source, stage, value,
- probability, created_date, updated_date, last_activity_date,
- expected_close_date, close_date, next_follow_up_date, owner,
- employees, engagement_score, activity_count`. Auto-detection matches
- common aliases (`deal_value/amount/budget` → `value`;
- `lead_source/channel` → `source`; `follow_up_date/due_date` →
- `next_follow_up_date`; full table in `ingest.ALIASES`). Headers are
- normalized (case/space/hyphen-insensitive), CSV comment lines starting
- with `#` are skipped (a `# SYNTHETIC` comment labels the dataset as
- sample data in every output), delimiters are sniffed, money parses
- `$12,000`, probability accepts `0.4` or `40` (percent), dates parse
- ISO plus common `MM/DD/YYYY`-style formats. JSON accepts a list of
- objects or `{"deals"|"leads"|"records"|"data"|"rows": [...]}`.
- `--map field=column,...` overrides detection; unknown fields/columns

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the export or builds the store.
- No HubSpot/Salesforce/Pipedrive connectors, email sending, calendar
- sync, or enrichment are built or claimed; adding one is a separate,
- explicitly-approved step with its own credentials. This agent
- Scoring tiers and stage probabilities are stated defaults, not
- fitted to Erik's win history — calibrate them once real closed
- deals exist; until then treat grades/forecast as triage, not truth.
- Stage conversion is a snapshot, not a historical funnel (above);
- time-in-stage is unavailable without stage-entry dates (age since
- created is reported instead, labeled as such).
- Single-file, in-memory analysis + single-file store: right-sized
- for a solo/small-team pipeline (thousands of deals), not a
- multi-rep CRM with permissions, deduplication, or audit history
- beyond the activity log you write.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.713s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 1.224s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['gate', 'supplied'] |

## Limits / gate to real use
- claims to; the bundled example data is labeled synthetic everywhere
- with `#` are skipped (a `# SYNTHETIC` comment labels the dataset as
- stage conversion a snapshot, and calling synthetic data synthetic
- `examples/synthetic_deals.csv` (24 deals) +
- `examples/synthetic_activities.csv` (14 activities), as-of
- `unittest`: CSV/JSON ingest + aliases + synthetic labeling + stage
- every CLI subcommand + exit codes, demo on the synthetic examples,
