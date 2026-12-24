# Human Resources Agent

Vendor-neutral HR **planning/admin math** over records **you supply** as a
JSON export (or an employees-only CSV): employee directory, onboarding
checklist runs, PTO balances/requests/conflicts, performance review cycle
tracking, training/certification expiry alerts, turnover + headcount
analytics, and policy acknowledgment tracking. Coverage is reported first
and every missing section/field is marked **unavailable**, never invented.
Python 3.12, standard library only; no database, no connectors, no
network. Original code, no vendor branding.

**This is not legal, HR-policy, payroll, or benefits advice, and it makes
no compliance determination.** It counts what the supplied records show;
policy/law questions go to qualified HR/legal counsel. The gate to real
numbers is explicit: **Erik supplies an HR export** (from an HRIS,
spreadsheet, wherever) — nothing here connects to any HRIS or claims to,
and the bundled example data is labeled synthetic everywhere it appears.

**PII:** emails and phones are masked in every output
(`a***@example.com`, `***-***-0101`); raw contact details never leave the
ingest layer. Do not put SSNs or other sensitive identifiers in the input
file — none of this math needs them.

## Quick start

```bash
cd ~/workspace/human-resources-agent
python3 -m hragent demo                                        # labeled synthetic sample
python3 -m hragent analyze    path/to/hr.json --as-of 2026-12-01
python3 -m hragent directory  path/to/hr.json --department Engineering
python3 -m hragent directory  path/to/employees.csv --search ann
python3 -m hragent onboarding path/to/hr.json
python3 -m hragent pto        path/to/hr.json
python3 -m hragent reviews    path/to/hr.json
python3 -m hragent training   path/to/hr.json --expiring-within 60
python3 -m hragent analytics  path/to/hr.json
python3 -m hragent policies   path/to/hr.json
python3 -m hragent report     path/to/hr.json                  # Markdown
python3 -m hragent report     path/to/hr.json --format json --out report.json
python3 -m unittest discover -s tests -v                       # 15 tests
```

`--as-of YYYY-MM-DD` defaults to today; overdue/expiry/turnover math is
relative to it (the demo pins 2026-12-01 to match the sample). JSON on
stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable sections are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Input schema

One JSON object; every section is optional, and an absent section makes
only its own analysis unavailable:

```json
{
  "synthetic": true,
  "employees": [{"employee_id","name","email","phone","department",
                 "title","manager_id","location","start_date",
                 "end_date","status","pto_balance_days"}],
  "pto_requests": [{"request_id","employee_id","start_date","end_date",
                    "days","status","type"}],
  "reviews": [{"employee_id","cycle","due_date","completed_date",
               "rating","status"}],
  "training": [{"employee_id","course","completed_date","expiry_date"}],
  "onboarding_tasks": [{"employee_id","task","due_date",
                        "completed_date","status"}],
  "policies": [{"policy_id","name","version"}],
  "policy_acknowledgments": [{"employee_id","policy_id",
                              "acknowledged_date"}]
}
```

A bare JSON list, or a CSV, is treated as employees only (the other
sections then report unavailable). Employee headers map through common
aliases (`emp_id/full_name/dept/hire_date/work_email/...`, full table in
`ingest.ALIASES`); dates parse ISO plus common `MM/DD/YYYY`-style formats;
a `# SYNTHETIC` CSV comment or `"synthetic": true` labels the dataset as
sample data in every output. Status defaults from the record itself
(`end_date` present → terminated, else active) only when no status field
is supplied.

## Architecture

```
JSON/CSV export ─▶ ingest.py      sections, alias mapping, coverage,
                                  email/phone masking
                   ├─ directory.py   masked directory, search/department
                   ├─ onboarding.py  checklist completion + overdue
                   ├─ pto.py         balances, requests, overlap conflicts
                   ├─ reviews.py     cycle due/completed, ratings dist.
                   ├─ training.py    expired / expiring-soon alerts
                   ├─ analytics.py   headcount, trend, turnover, tenure
                   ├─ policies.py    acknowledgment rates + missing list
                   └─ report.py      analyze() assembly + Markdown
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  5 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
which sections were present/missing and the as-of date. A missing section
returns `{"available": false, "value": null, "reason": "..."}` — the
agent is instructed (SYSTEM_PROMPT.md) to quote that reason, not fill the
gap.

## Definitions (and their limits)

| Metric | Definition | Needs |
|---|---|---|
| Directory | active employees (terminated excluded unless flagged), PII masked | employees |
| Onboarding completion | completed tasks / tasks per employee; overdue = incomplete and due before as-of | onboarding_tasks |
| PTO balance stats | mean/total/low (<2d) over employees **with** a recorded balance; missing balances counted, never accrued by assumption | pto_balance_days |
| PTO request days | explicit `days`, else Mon–Fri inclusive (holidays unknown, not subtracted; basis stated per request) | pto_requests |
| PTO conflicts | overlapping approved/pending requests: same employee, or same department; plus requests exceeding known balance. A planning flag — whether simultaneous leave is a problem depends on coverage rules not supplied | pto_requests (+department/balance) |
| Review cycle | completed (date or status) / total per cycle, overdue list, ratings distribution as recorded, mean of numeric ratings (scale meaning is the source system's) | reviews |
| Training alerts | expired (expiry < as-of), expiring within N days (default 60); records with no expiry date counted separately — validity periods never assumed | training |
| Turnover (12m) | terminations in trailing 365 days / average headcount ((headcount 365d ago + now)/2), headcount reconstructed from start/end dates | start/end dates |
| Headcount trend | month-end headcount, trailing 12 months, from recorded dates only | start_date |
| Policy acknowledgment | acknowledged / active employees per policy, with missing list | policies (+acknowledgments) |

## LangChain tools

`hragent/langchain_tools.py`: `analyze_hr(path, as_of="")`,
`employee_directory(path, search="", department="")`,
`pto_status(path, as_of="")`,
`training_alerts(path, as_of="", expiring_within_days=60)`,
`workforce_analytics(path, as_of="")` — JSON strings, wrapped with
`@tool` when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage and
missing sections, refusing legal/HR-advice framing, keeping PII masked,
stating methods, and calling synthetic data synthetic every time its
numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m hragent demo` runs the full pipeline on
`examples/synthetic_hr.json` — **generated sample data (seed 42), not
Erik's or any real company's employees** (see `examples/README.md`).
As-of 2026-12-01, rerun 2026-12-24:

- 28 employee records (24 active, 6 per department across
  Engineering/Sales/Operations/Support; 4 terminated), all 7 sections
  present, 0 parse errors
- Onboarding: 3 employees, 15/18 tasks (83.3%), 1 overdue
  (E001 "Buddy assigned", 8 days)
- PTO: avg balance **9.12d** (total 218.8d, 2 employees under 2d);
  7 requests (3 approved / 3 pending / 1 denied), 1 same-department
  overlap conflict (Engineering, P1×P2, 2026-12-23..29), 1 pending
  request exceeding known balance (P7: 15d vs 3.0d)
- Reviews 2026-H2: 18/24 completed (75.0%), 6 overdue by 11 days;
  ratings {4: 9, 5: 4, 3: 4, 2: 1}, avg **3.889**
- Training: 15 records — 3 expired (OSHA 10, 47 days), 6 expiring
  within 60d, 3 with no expiry date recorded
- Analytics: hires 3 / terminations 4 (trailing 12m), turnover
  **16.33%** (4 / avg headcount 24.5), avg tenure 2.39 years;
  headcount trend 25 (2026-01) → 21 (2026-08/09) → 24 (2026-12)
- Policies: Code of Conduct 22/24 (91.7%), Remote Work 19/24 (79.2%),
  Data Handling 15/24 (62.5%)

These are sample-data artifacts, quoted only to show the math runs.

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
coverage + synthetic labeling, employees-CSV aliases with missing
sections unavailable (never invented), bad-input errors, PII masking
(raw email/phone absent from output), directory filters, onboarding
overdue math, PTO business-days/conflict/over-balance, review cycle +
ratings, training expiry buckets, policy ack rate, hand-checked
turnover math (1 / avg headcount 3 = 33.33%), Markdown report labeling
+ masking, every CLI subcommand + exit codes, demo on the synthetic
example, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the export. No HRIS/payroll/benefits
  connectors are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- **Not advice:** no legal/HR-policy/payroll/benefits guidance, no
  compliance determination, no leave approval — flags are prompts to
  check records and coverage.
- Read-only: nothing is written back to any HR system; approvals,
  reminders, and record edits happen in the source system, not here.
- Quality is bounded by the export: unrecorded departures, tasks,
  acknowledgments, or expiry dates are invisible and reported as
  missing, not assumed. PTO day counts ignore holidays unless an
  explicit `days` field is supplied.
- Single-file, in-memory analysis: right-sized for small/mid-size
  workforces, not an HRIS replacement.

## License

MIT — see LICENSE.
