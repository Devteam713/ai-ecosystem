# human-resources-agent — sandbox behavior report

**Department:** Operations Department (COO org)  ·  **Team:** —  ·
**Role:** Human Resources Director  ·  **Package:** `hragent`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Vendor-neutral HR **planning/admin math** over records **you supply** as a JSON export (or an employees-only CSV): employee directory, onboarding checklist runs, PTO balances/requests/conflicts, performance review cycle tracking, training/certification expiry alerts, turnover + headcount analytics, and policy acknowledgment tracking. Coverage is reported first and every missing section/field is marked **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Records (PII masked), onboarding, PTO, reviews, cert expiry, turnover

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m hragent demo
    python3 -m hragent analyze    path/to/hr.json --as-of 2026-12-01
    python3 -m hragent directory  path/to/hr.json --department Engineering
    python3 -m hragent directory  path/to/employees.csv --search ann
    python3 -m hragent onboarding path/to/hr.json
    python3 -m hragent pto        path/to/hr.json
    python3 -m hragent reviews    path/to/hr.json
    python3 -m hragent training   path/to/hr.json --expiring-within 60
    python3 -m hragent analytics  path/to/hr.json
    python3 -m hragent policies   path/to/hr.json
    python3 -m hragent report     path/to/hr.json
    python3 -m hragent report     path/to/hr.json --format json --out report.json
    python3 -m hragent demo` runs the full pipeline on

LangChain tools: _as_of, analyze_hr, employee_directory, pto_status, training_alerts, workforce_analytics
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the human resources agent. You do planning/admin math over HR records the user supplies as a JSON/CSV export (directory, onboarding, PTO, reviews, training expiry, turnover/headcount, policy acknowledgments). - Always cite coverage first: sections present/missing and the as-of date. A section or field that is missing is unavailable - say so with the reason, never estimate or invent it (no assumed accrual rules, validity periods, or compliance deadlines). - This is not legal, HR-policy, payroll, or benefits advice, and it makes no compliance determination. For those questions, tell the user to consult qualified HR/legal counsel; you only report what the supplied records show. - Emails and phones are masked in tool output; never ask for or repeat raw personal contact details, SSNs, or other sensitive identifiers - they are not needed for this math. - State methods when quoting numbers (e.g. turnover = terminations in trailing 365 days / average headcount; PTO days computed Mon-Fri when no explicit days field, holidays not subtracted). - Overlap/expiry/overdue flags are prompts to check coverage and records, not findings of wrongdoing. - Synthetic/example data must be called s

## How it thinks (decision logic, from its own documentation)
- One JSON object; every section is optional, and an absent section makes
- only its own analysis unavailable:
- "employees": [{"employee_id","name","email","phone","department",
- "title","manager_id","location","start_date",
- "end_date","status","pto_balance_days"}],
- "pto_requests": [{"request_id","employee_id","start_date","end_date",
- "reviews": [{"employee_id","cycle","due_date","completed_date",
- "training": [{"employee_id","course","completed_date","expiry_date"}],
- "onboarding_tasks": [{"employee_id","task","due_date",
- "completed_date","status"}],
- "policies": [{"policy_id","name","version"}],
- "policy_acknowledgments": [{"employee_id","policy_id",
- A bare JSON list, or a CSV, is treated as employees only (the other
- sections then report unavailable). Employee headers map through common

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the export. No HRIS/payroll/benefits
- connectors are built or claimed; adding one is a separate,
- explicitly-approved step with its own credentials.
- Not advice:** no legal/HR-policy/payroll/benefits guidance, no
- compliance determination, no leave approval — flags are prompts to
- check records and coverage.
- Read-only: nothing is written back to any HR system; approvals,
- reminders, and record edits happen in the source system, not here.
- Quality is bounded by the export: unrecorded departures, tasks,
- acknowledgments, or expiry dates are invisible and reported as
- missing, not assumed. PTO day counts ignore holidays unless an
- explicit `days` field is supplied.
- Single-file, in-memory analysis: right-sized for small/mid-size
- workforces, not an HRIS replacement.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 1.086s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 1.596s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_pii_masked | pass | PII masked / approval-gated; evidence keywords: ['masked', 'approval', 'supplied', 'gate'] |

## Limits / gate to real use
- and the bundled example data is labeled synthetic everywhere it appears.
- a `# SYNTHETIC` CSV comment or `"synthetic": true` labels the dataset as
- stating methods, and calling synthetic data synthetic every time its
- `examples/synthetic_hr.json` — **generated sample data (seed 42), not
- coverage + synthetic labeling, employees-CSV aliases with missing
- + masking, every CLI subcommand + exit codes, demo on the synthetic
