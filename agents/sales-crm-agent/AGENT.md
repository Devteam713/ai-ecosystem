# Sales CRM Agent — AGENT.md

**Agent:** `sales-crm-agent`  
**Role:** VP of Sales  
**Department:** Revenue Department (CRO org)  
**Team:** — (department staff, no named team)  
**Data source:** supplied — no CRM connector; supplied pipeline  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Pipeline, lead scoring, weighted forecast, follow-ups, stale deals.**

Pipeline, lead scoring, weighted forecast, deal velocity, follow-up due lists, stale-deal flags, conversion by stage/source and an activity log over deal/lead data **you supply** as CSV/JSON, plus a local JSON store you own for day-to-day updates. Python 3.12, standard library only; no database server, no connectors, no network. Original code, no vendor branding. The gate to real numbers is explicit: **Erik supplies a CSV/JSON export** (from a spreadsheet or any CRM) or builds the store up with `add`/`import`. Nothing here connects to HubSpot/Salesforce/etc. or claims to; the bundled example data is labeled synthetic everywhere it appears, and every missing input is reported **unavailable**, never invented.

Specific duties:
- Lead scoring
- Weighted forecast
- Follow-ups
- Stale deals

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m salescrm demo
python3 -m salescrm conversion deals.csv
python3 -m salescrm import deals.csv --store crm.json
python3 -m salescrm activities --store crm.json --id D25
```

LangChain tools: `_as_of`, `analyze_pipeline`, `followup_list`, `forecast_pipeline`, `score_open_leads`.

- Pipeline, lead scoring, weighted forecast, deal velocity, follow-up due lists, stale-deal flags, conversion by stage/source and an activity log over deal/lead data **you supply** as CSV/JSON, plus a local JSON store you own for day-to-day updates.
- The gate to real numbers is explicit: **Erik supplies a CSV/JSON export** (from a spreadsheet or any CRM) or builds the store up with add/import.
- Nothing here connects to HubSpot/Salesforce/etc. or claims to; the bundled example data is labeled synthetic everywhere it appears, and every missing input is reported **unavailable**, never invented.
- JSON on stdout except report (Markdown by default).
- Exit codes: **0** ok (unavailable metrics are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr. --as-of pins the reference date for recency/follow-up/stale math (default: today) so runs are reproducible.

## How it thinks (decision rules)

- Pipeline, lead scoring, weighted forecast, deal velocity, follow-up due lists, stale-deal flags, conversion by stage/source and an activity log over deal/lead data **you supply** as CSV/JSON, plus a local JSON store you own for day-to-day updates.
- The gate to real numbers is explicit: **Erik supplies a CSV/JSON export** (from a spreadsheet or any CRM) or builds the store up with add/import.
- Nothing here connects to HubSpot/Salesforce/etc. or claims to; the bundled example data is labeled synthetic everywhere it appears, and every missing input is reported **unavailable**, never invented.
- Exit codes: **0** ok (unavailable metrics are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr. --as-of pins the reference date for recency/follow-up/stale math (default: today) so runs are reproducible.
- Design invariant: **coverage before conclusions.** Every result carries which canonical fields were mapped, which are missing, and parse-error counts.
- A missing input scores 0 for that component and is listed in missing_inputs — so a thin record scores low *because data is missing*, which the breakdown makes visible.
- Open deals missing value/stage are excluded and counted. - **Deal velocity:** win rate = won/(won+lost) on closed deals; average sales cycle = mean close_date − created_date for won deals with both dates (median + n reported); pipeline velocity/day = (open deals with value × avg open value × win rate) / avg cycle.

## What it must never do — defenses, boundaries, gates

- A metric whose inputs are missing is unavailable — say so with the reason, never estimate or invent it. - Lead scores are rule-based, not a model: quote the component breakdown and any missing inputs that scored 0. - Weighted forecast and pipeline velocity are estimates: state the probability basis (supplied vs stage default) and the formula inputs. - Stage conversion is a current-stage snapshot, not a historical funnel, unless stage-history data was supplied.
- Say which. - Follow-up and stale lists only cover deals that have the relevant dates; report how many open deals lack them. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as real pipeline. - If headers don't map, ask for the column meanings or an explicit --map field=column mapping instead of guessing.
- **Lead scoring (0–100, rule-based, not a model):** value ≤25 (≥50k:25 … >0:2), employees ≤15 (≥500:15 … ≥1:3), engagement ≤25 (`engagement_score`/4, else `activity_count` tiers), completeness ≤15 (email/company/name, 5 each), recency ≤20 (last touch ≤2d:20 … ≤30d:5). Grades A/hot ≥75, B/warm ≥55, C/nurture ≥35, else D/cold. A missing input scores 0 for that component and is listed in `missing_inputs` — so a thin record scores low *because data is missing*, which the breakdown makes visible. T…
- **Weighted forecast (estimate):** Σ value × probability over open deals. Probability is the supplied value when present, else the stage default (new .05, contacted .10, qualified .25, proposal .50, negotiation .75); basis counts are reported, plus weighted totals by expected-close month and how many forecast deals lack that date. Open deals missing value/stage are excluded and counted.
- **Deal velocity:** win rate = won/(won+lost) on closed deals; average sales cycle = mean `close_date − created_date` for won deals with both dates (median + n reported); pipeline velocity/day = (open deals with value × avg open value × win rate) / avg cycle. Each piece is unavailable with a reason when its inputs are absent. Historical win rate/cycle applied to today's pipeline breaks if deal mix shifts — the caveat ships in the output.
- **Follow-ups:** open deals with `next_follow_up_date ≤ as-of` (sorted most-overdue first), plus upcoming within N days. Open deals with no follow-up date are counted, not scheduled by guess.
- **Stale flags:** open deals with no touch in >`--stale-days` (default 14; last touch = `last_activity_date`, else `updated_date`, else `created_date`, basis named per deal), an overdue follow-up, or a passed expected-close date. Each flag lists its reasons.
- **Conversion:** by stage is a **current-stage snapshot** — a deal at stage S counts as having reached every earlier stage; lost deals are excluded because the stage they reached is not in the input. That is not a historical funnel; a true funnel needs stage-history data. By source: deals, won/lost/open, win rate on closed deals (unavailable when a source has none closed), qualified-or-beyond share, open and weighted pipeline value.
- **Activity log:** from an `--activities` CSV/JSON (`deal_id, date, type, note, owner`) or the store's log. Summary gives counts by type, deals with/without activity, activities pointing at unknown deal ids, and last activity per deal. With no log supplied it is unavailable — activity is never inferred from deal rows.
- **Store:** one JSON file, merge-by-id import, `add`, `stage` moves (auto-logged as `stage_change`, sets close date on won/lost), `log` (updates last-activity + optional next follow-up). Atomic writes via temp-file replace. No multi-user locking, no sync, no hosted CRM — it is a file you own and can export back to CSV/JSON.
- **Real data gate:** Erik supplies the export or builds the store. No HubSpot/Salesforce/Pipedrive connectors, email sending, calendar sync, or enrichment are built or claimed; adding one is a separate, explicitly-approved step with its own credentials. This agent never contacts a lead.
- Scoring tiers and stage probabilities are stated defaults, not fitted to Erik's win history — calibrate them once real closed deals exist; until then treat grades/forecast as triage, not truth.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Revenue Department (CRO org)):** `community-agent` (Community Manager); `customer-success-agent` (Customer Success Manager); `customer-support-agent` (Customer Support Lead); `ecommerce-agent` (E-commerce Manager); `marketing-agent` (VP of Marketing); `partnerships-bd-agent` (Partnerships / BD Manager); `pr-communications-agent` (PR & Communications Manager); `social-media-agent` (Social Media Manager).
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
| normal_demo | pass | exit=0 0.691s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 1.279s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['gate', 'supplied'] |

## Limits + gate to real use

- **Supplied-data only:** no CRM connector; supplied pipeline. Real use = Erik supplies the exports/records named in the README.
- **Lead scoring (0–100, rule-based, not a model):** value ≤25 (≥50k:25 … >0:2), employees ≤15 (≥500:15 … ≥1:3), engagement ≤25 (`engagement_score`/4, else `activity_count` tiers), completeness ≤15 (email/company/name, 5 each), recency ≤20 (last touch ≤2d:20 … ≤30d:5). Grades A/hot ≥75, B/warm ≥55, C/nurture ≥35, else D/cold. A missing input scores 0 for that component and is listed in `missing_inputs` — so a thin record scores low *because data is missing*, which the breakdown makes visible. T…
- **Weighted forecast (estimate):** Σ value × probability over open deals. Probability is the supplied value when present, else the stage default (new .05, contacted .10, qualified .25, proposal .50, negotiation .75); basis counts are reported, plus weighted totals by expected-close month and how many forecast deals lack that date. Open deals missing value/stage are excluded and counted.
- **Deal velocity:** win rate = won/(won+lost) on closed deals; average sales cycle = mean `close_date − created_date` for won deals with both dates (median + n reported); pipeline velocity/day = (open deals with value × avg open value × win rate) / avg cycle. Each piece is unavailable with a reason when its inputs are absent. Historical win rate/cycle applied to today's pipeline breaks if deal mix shifts — the caveat ships in the output.
- **Follow-ups:** open deals with `next_follow_up_date ≤ as-of` (sorted most-overdue first), plus upcoming within N days. Open deals with no follow-up date are counted, not scheduled by guess.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
