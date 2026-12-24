# Security Awareness Agent

Tracker/analytics for an **authorized internal** security-awareness
program, over results **you supply**: simulation-campaign counts,
training completions, policy acknowledgments, and an awareness content
calendar. Python 3.12, standard library only; no database, no connectors,
no network, no secrets. Original code, no vendor branding.

> **HARD BOUNDARY — tracker only.** This agent never sends phishing or
> simulation messages, never creates lures or deceptive content for third
> parties, and never targets anyone. It computes rates and trends from
> counts/results an authorized program operator already collected.
> Defensive/authorized use only. The same boundary is in
> `SYSTEM_PROMPT.md` and in every report header.

Coverage is reported first and every missing section/field is marked
**unavailable** with a reason, never invented. **Person identifiers are
masked in every output** (`a***@e***.invalid#1a2b3c4d` — first letter,
masked domain, stable hash suffix so the program owner can correlate
repeat-clicker rows without the report naming anyone). Bundled example
data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/security-awareness-agent
python3 -m secaware demo                                        # labeled synthetic sample
python3 -m secaware analyze   path/to/bundle.json               # everything, JSON
python3 -m secaware campaigns path/to/bundle.json               # tracker + repeat clickers
python3 -m secaware campaigns path/to/campaigns.csv             # CSV = campaigns only
python3 -m secaware training  path/to/bundle.json --as-of 2026-12-15
python3 -m secaware policies  path/to/bundle.json
python3 -m secaware calendar  path/to/bundle.json
python3 -m secaware risk      path/to/bundle.json               # department trend
python3 -m secaware report    path/to/bundle.json               # Markdown
python3 -m secaware report    path/to/bundle.json --format json --out report.json
python3 -m unittest discover -s tests -v                        # 16 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable sections are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr. `--as-of` defaults to `as_of`
in the file, else today.

## Input format

One JSON bundle (any section may be omitted → that analysis is
unavailable), or a campaigns-only CSV
(`campaign_id,date,sent,opened,clicked,reported`, `# SYNTHETIC` comment
labels sample data):

```json
{
  "as_of": "2026-12-15",
  "campaigns": [{
    "campaign_id": "2026-Q4", "date": "2026-11-15",
    "sent": 100, "opened": 60, "clicked": 12, "reported": 30,
    "departments": [{"department": "Ops", "sent": 50,
                     "clicked": 8, "reported": 15}],
    "participants": [{"person_id": "…", "department": "Ops",
                      "clicked": true, "reported": false}]
  }],
  "training": [{"person_id": "…", "department": "Ops",
                "course": "Phishing Basics", "completed": true,
                "due_date": "2026-11-30", "completed_date": "2026-11-20"}],
  "policies": [{"person_id": "…", "department": "Ops", "policy": "AUP v3",
                "acknowledged": false, "due_date": "2026-11-30"}],
  "calendar": [{"date": "2026-12-20", "topic": "MFA and passkeys",
                "channel": "lunch-and-learn", "audience": "all",
                "status": "scheduled"}]
}
```

Section aliases (`simulations`, `training_records`,
`policy_acknowledgments`, `content_calendar`, …) and common field aliases
(`sent_count`, `clicks`, `employee_id`, `email`, …) are accepted; see
`secaware/ingest.py`. Status strings (`completed`, `pending`, …) parse as
booleans. Treat the input file itself as sensitive HR-adjacent data: the
tool masks outputs, but the source file still holds raw identifiers —
store it accordingly and never commit real exports.

## What it computes (and limits)

- **Campaign tracker**: per campaign and overall open/click/report rates,
  click-to-open, and resilience (`reported / (clicked + reported)`).
  Overall rates use only campaigns supplying both numerator and `sent`,
  with `campaigns_included` stated. Inconsistent counts (e.g.
  `clicked > sent`) produce warnings, never silent corrections. A rate
  with a missing/zero denominator is unavailable.
- **Repeat clickers**: from participant-level rows only — people who
  clicked in ≥ `--repeat-threshold` campaigns (default 2), masked, with
  departments and a supportive refresher-training follow-up. Aggregate
  counts alone → unavailable, honestly. Flags are a training prompt, not
  a disciplinary finding; small samples and differing campaign difficulty
  make raw comparisons unfair without program context.
- **Training / policy tracking**: completion rate overall, by department
  and by course/policy; overdue list (masked, days overdue vs `--as-of`).
  Unknown-status records are excluded from the denominator and counted
  separately — never assumed done or not done.
- **Content calendar**: upcoming items, next item, overdue planned items
  (past date still `planned/scheduled/draft`), months covered, gap months
  with no content, counts by channel/status.
- **Department risk trend**: per department per month, from a supplied
  department breakdown, else campaign-department totals, else participant
  rows (basis stated). `risk_index_pp = click_rate_pct − report_rate_pct`
  (percentage points, lower is better) — a transparent tracking index,
  **not** a predictive risk model. Trend direction: delta < −1pp
  improving, > +1pp worsening, else flat (needs ≥2 dated periods).
  Training/policy completion joins by department; flags use operator
  default thresholds (latest click > 10%, training < 90%, policy < 95%),
  labeled as such. Department aggregates only, no individual ranking.

## Architecture

```
bundle.json / campaigns.csv ─▶ ingest.py    aliases, typed parsing,
                                            synthetic labeling, masking
                               analytics.py campaigns/repeat-clickers,
                                            training, policies, calendar,
                                            department risk trend
                               report.py    analyze() + Markdown (masked)
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py       fleet feedback hook (see LEARNING.md)
```

## LangChain tools

`secaware/langchain_tools.py`: `analyze_awareness(path, as_of="")`,
`campaign_summary(path, repeat_threshold=2)`,
`department_risk(path, as_of="")`, `training_and_policy(path, as_of="")`
— JSON strings, wrapped with `@tool` when `langchain_core` is importable,
plain functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`)
states the tracker-only boundary and requires refusing send/lure/target
requests, citing coverage, keeping identifiers masked, and calling
synthetic data synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m secaware demo` runs `examples/synthetic_awareness.json` —
**generated sample data (40 invented people at `example.invalid`, 3
campaigns, deterministic; see `examples/README.md`), not any real
organization's records**. Rerun 2026-12-24, as of 2026-12-15:

- Coverage: 3 campaigns, 80 training records, 40 policy records,
  5 calendar items, no missing sections
- Click rate **27.5% → 22.5% → 15.0%** across SYN-C1..C3; report rate
  **20.0% → 20.0% → 30.0%**; resilience 42.11% → 66.67%; overall click
  21.67% (26/120), report 23.33% (28/120), open 61.67%
- Repeat clickers: **5 flagged** of 40 (clicked in ≥2 campaigns), masked
- Training completion **82.5%** (66/80), 6 overdue; policy acknowledgment
  **92.5%** (37/40), 3 overdue
- Calendar: 5 items, 2 upcoming, next 2026-12-20 "MFA and passkeys",
  1 overdue planned, gap month 2027-01
- Department risk trend: all four departments improving Sep→Nov
  (Operations −33.32pp, Engineering −20.0pp, Sales −20.0pp,
  Finance −12.5pp) — sample-data artifacts, quoted only to show the math

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
masking (stable, no raw identifier), synthetic labeling, CSV ingest,
hand-checked click/report/resilience/overall rates, masked repeat
clicker, missing/zero-denominator unavailability, inconsistency warnings,
training rate with unknown-status exclusion + masked overdue, policy
tracking, calendar upcoming/overdue/gap, department risk index + trend,
risk unavailability without department data, masked Markdown report with
boundary + synthetic banner, every CLI subcommand + exit codes, demo
numbers, LangChain tools + prompt boundary.

## Honest limits / gates

- **Real data gate:** the operator supplies exports from their authorized
  program platform. No platform connectors, sending infrastructure, or
  lure content exist here or are claimed; adding a connector is a
  separate, explicitly-approved step.
- Masking is pseudonymization for reports, not anonymization: someone
  holding the source list can re-derive the hash suffix. Keep source
  exports access-controlled; share reports, not raw files.
- Rates are only as good as supplied counts and campaign comparability;
  open rates in particular are distorted by mail-client image proxies in
  most platforms — prefer click/report/resilience for trend decisions.
- Single-file, in-memory analysis; right-sized for program exports, not a
  warehouse or an HR system of record.

## License

MIT — see LICENSE.
