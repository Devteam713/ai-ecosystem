# Sales CRM Agent

Pipeline, lead scoring, weighted forecast, deal velocity, follow-up
due lists, stale-deal flags, conversion by stage/source and an
activity log over deal/lead data **you supply** as CSV/JSON, plus a
local JSON store you own for day-to-day updates. Python 3.12,
standard library only; no database server, no connectors, no network.
Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies a CSV/JSON
export** (from a spreadsheet or any CRM) or builds the store up with
`add`/`import`. Nothing here connects to HubSpot/Salesforce/etc. or
claims to; the bundled example data is labeled synthetic everywhere
it appears, and every missing input is reported **unavailable**,
never invented.

## Quick start

```bash
cd ~/workspace/sales-crm-agent
python3 -m salescrm demo                                        # labeled synthetic sample
python3 -m salescrm analyze    deals.csv --as-of 2026-12-24     # everything, JSON
python3 -m salescrm analyze    deals.csv --activities acts.csv
python3 -m salescrm pipeline   deals.csv
python3 -m salescrm score      deals.csv --min-score 55
python3 -m salescrm forecast   deals.csv                        # weighted forecast + velocity
python3 -m salescrm followups  deals.csv --as-of 2026-12-24
python3 -m salescrm stale      deals.csv --stale-days 14
python3 -m salescrm conversion deals.csv
python3 -m salescrm report     deals.csv                        # Markdown (--format json, --out file)
python3 -m salescrm export     deals.csv --out normalized.json  # or .csv
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m salescrm analyze odd.csv --map value=deal_amount,stage=phase
# Local store (single JSON file you own):
python3 -m salescrm import deals.csv --store crm.json           # merge by id
python3 -m salescrm add    --store crm.json --id D25 --name "Fay" --company Acme --stage qualified --value 7000
python3 -m salescrm stage  --store crm.json --id D25 --to proposal
python3 -m salescrm log    --store crm.json --id D25 --type call --note "Spoke" --next-follow-up 2026-12-30
python3 -m salescrm list   --store crm.json --stage proposal
python3 -m salescrm activities --store crm.json --id D25
python3 -m unittest discover -s tests -v                        # 15 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes:
**0** ok (unavailable metrics are reported in-band, not errors),
**2** usage/input error with a clean `error: ...` on stderr.
`--as-of` pins the reference date for recency/follow-up/stale math
(default: today) so runs are reproducible.

## Architecture

```
CSV/JSON export ─▶ ingest.py  schema mapping (aliases + --map override),
                              typed parsing, stage synonyms, coverage
                   └─ core.py   scoring, pipeline, weighted forecast,
                                velocity, follow-ups, stale, conversion,
                                activity summary
                   └─ report.py analyze() assembly + Markdown rendering
store.py          local JSON store: import (merge by id), add, stage
                  moves + activity log (atomic writes)
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result
carries which canonical fields were mapped, which are missing, and
parse-error counts. A metric whose inputs are absent returns
`{"value": null, "available": false, "reason": "..."}` — the agent
is instructed (SYSTEM_PROMPT.md) to quote that reason, not fill the gap.

## Schema mapping

Canonical fields: `id, name, company, email, source, stage, value,
probability, created_date, updated_date, last_activity_date,
expected_close_date, close_date, next_follow_up_date, owner,
employees, engagement_score, activity_count`. Auto-detection matches
common aliases (`deal_value/amount/budget` → `value`;
`lead_source/channel` → `source`; `follow_up_date/due_date` →
`next_follow_up_date`; full table in `ingest.ALIASES`). Headers are
normalized (case/space/hyphen-insensitive), CSV comment lines starting
with `#` are skipped (a `# SYNTHETIC` comment labels the dataset as
sample data in every output), delimiters are sniffed, money parses
`$12,000`, probability accepts `0.4` or `40` (percent), dates parse
ISO plus common `MM/DD/YYYY`-style formats. JSON accepts a list of
objects or `{"deals"|"leads"|"records"|"data"|"rows": [...]}`.
`--map field=column,...` overrides detection; unknown fields/columns
are clean errors naming the actual columns. A row with no id gets a
positional `row-N` id, labeled `id_source: assigned_by_row_position`.

**Pipeline stages:** `new → contacted → qualified → proposal →
negotiation → won / lost`. Synonyms normalize (`closed_won`→won,
`quote_sent`→proposal, `mql/sql`→qualified, …); an unrecognized stage
is counted as a parse error and the deal is excluded from stage math,
never silently bucketed.

## Definitions (and their limits)

- **Lead scoring (0–100, rule-based, not a model):** value ≤25
  (≥50k:25 … >0:2), employees ≤15 (≥500:15 … ≥1:3), engagement ≤25
  (`engagement_score`/4, else `activity_count` tiers), completeness
  ≤15 (email/company/name, 5 each), recency ≤20 (last touch ≤2d:20 …
  ≤30d:5). Grades A/hot ≥75, B/warm ≥55, C/nurture ≥35, else D/cold.
  A missing input scores 0 for that component and is listed in
  `missing_inputs` — so a thin record scores low *because data is
  missing*, which the breakdown makes visible. Tune the tiers in
  `core.score_lead` to your deal sizes; they are stated rules, not
  learned weights.
- **Weighted forecast (estimate):** Σ value × probability over open
  deals. Probability is the supplied value when present, else the
  stage default (new .05, contacted .10, qualified .25, proposal .50,
  negotiation .75); basis counts are reported, plus weighted totals
  by expected-close month and how many forecast deals lack that date.
  Open deals missing value/stage are excluded and counted.
- **Deal velocity:** win rate = won/(won+lost) on closed deals;
  average sales cycle = mean `close_date − created_date` for won
  deals with both dates (median + n reported); pipeline velocity/day
  = (open deals with value × avg open value × win rate) / avg cycle.
  Each piece is unavailable with a reason when its inputs are absent.
  Historical win rate/cycle applied to today's pipeline breaks if
  deal mix shifts — the caveat ships in the output.
- **Follow-ups:** open deals with `next_follow_up_date ≤ as-of`
  (sorted most-overdue first), plus upcoming within N days. Open
  deals with no follow-up date are counted, not scheduled by guess.
- **Stale flags:** open deals with no touch in >`--stale-days`
  (default 14; last touch = `last_activity_date`, else
  `updated_date`, else `created_date`, basis named per deal), an
  overdue follow-up, or a passed expected-close date. Each flag lists
  its reasons.
- **Conversion:** by stage is a **current-stage snapshot** — a deal
  at stage S counts as having reached every earlier stage; lost deals
  are excluded because the stage they reached is not in the input.
  That is not a historical funnel; a true funnel needs stage-history
  data. By source: deals, won/lost/open, win rate on closed deals
  (unavailable when a source has none closed), qualified-or-beyond
  share, open and weighted pipeline value.
- **Activity log:** from an `--activities` CSV/JSON
  (`deal_id, date, type, note, owner`) or the store's log. Summary
  gives counts by type, deals with/without activity, activities
  pointing at unknown deal ids, and last activity per deal. With no
  log supplied it is unavailable — activity is never inferred from
  deal rows.
- **Store:** one JSON file, merge-by-id import, `add`, `stage` moves
  (auto-logged as `stage_change`, sets close date on won/lost),
  `log` (updates last-activity + optional next follow-up). Atomic
  writes via temp-file replace. No multi-user locking, no sync, no
  hosted CRM — it is a file you own and can export back to CSV/JSON.

## LangChain tools

`salescrm/langchain_tools.py`: `analyze_pipeline(path, as_of, mapping)`,
`score_open_leads(path, as_of, min_score)`, `forecast_pipeline(path)`,
`followup_list(path, as_of)` — JSON strings, wrapped with `@tool`
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage
and missing fields, quoting score components + missing inputs,
labeling forecast/velocity as estimates with their basis, calling
stage conversion a snapshot, and calling synthetic data synthetic
every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m salescrm demo` runs the full pipeline on
`examples/synthetic_deals.csv` (24 deals) +
`examples/synthetic_activities.csv` (14 activities), as-of
2026-12-24 — **generated sample data, not Erik's or any real
business's CRM records** (see `examples/README.md`). Rerun 2026-12-24:

- Pipeline: new 3, contacted 4, qualified 4, proposal 3,
  negotiation 3, won 4, lost 3 — 17 open deals
- Weighted forecast (estimate) **164,145** of 344,200 unweighted open
  pipeline; 16 of 17 open deals in the forecast (1 missing value),
  probability basis 14 stage-default / 2 supplied; by expected close:
  2026-12: 45,100, 2027-01: 112,275, 2027-02: 5,850 (3 deals undated)
- Velocity: win rate **57.14%** (4 won / 3 lost), avg cycle **43.8d**
  (median 45.5, n=4), avg open value 21,512.50, pipeline velocity
  **4,495.67/day** — sample-data artifacts, quoted only to show the
  math runs
- Top scored open leads: D01 Northwind Traders 89.0 A, D06 Fjord
  Shipping 87.8 A, D09 Ironclad Security 83.0 A, D02 Bluepeak
  Logistics 82.0 A, D17 Quartz Labs 81.2 A
- Follow-ups: **9 due** (most overdue D07, 16d), 4 upcoming within
  7 days, 4 open deals with no follow-up date
- Stale: **7 flagged** (D07 no touch in 24d + overdue follow-up;
  D17 also past its expected close date)
- Conversion snapshot: new 21 → contacted 18 (85.71%) → qualified 14
  (77.78%) → proposal 10 (71.43%) → negotiation 7 (70.0%) → won 4
  (57.14%); 3 lost excluded. By source win rate (closed): referral
  and partner 100% (2 and 1 closed — tiny n), ads 50%, web/outbound 0%
- Activity log: 14 activities (call 4, email 4, meeting 2,
  stage_change 3, note 1), 12 of 24 deals with activity, 1 activity
  for an unknown deal id (deliberate, to show the count)

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib
`unittest`: CSV/JSON ingest + aliases + synthetic labeling + stage
synonyms, `--map` override and its errors, money/probability parsing,
pipeline + weighted-forecast math on hand-checked fixtures, scoring
components + missing-input listing, velocity + unavailable-without-
closed-deals, follow-up/stale ordering and reasons, conversion by
stage/source, forecast unavailability without values, store
import-merge/add/stage/log + duplicate and unknown-id errors,
CSV/JSON export round-trip, activity summary + Markdown report,
every CLI subcommand + exit codes, demo on the synthetic examples,
LangChain tools.

## Honest limits / gates

- **Real data gate:** Erik supplies the export or builds the store.
  No HubSpot/Salesforce/Pipedrive connectors, email sending, calendar
  sync, or enrichment are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials. This agent
  never contacts a lead.
- Scoring tiers and stage probabilities are stated defaults, not
  fitted to Erik's win history — calibrate them once real closed
  deals exist; until then treat grades/forecast as triage, not truth.
- Stage conversion is a snapshot, not a historical funnel (above);
  time-in-stage is unavailable without stage-entry dates (age since
  created is reported instead, labeled as such).
- Single-file, in-memory analysis + single-file store: right-sized
  for a solo/small-team pipeline (thousands of deals), not a
  multi-rep CRM with permissions, deduplication, or audit history
  beyond the activity log you write.
- Currency is not detected or converted; normalize multi-currency
  exports before ingest. Duplicate people across ids are not merged.

## License

MIT — see LICENSE.
