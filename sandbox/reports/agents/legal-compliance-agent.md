# legal-compliance-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** —  ·
**Role:** General Counsel (tracking)  ·  **Package:** `legalcompliance`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
**Tracking only — not legal advice.** A contract register, obligation/ deadline tracker, compliance checklist runs, document inventory with versioning, and risk-register scoring over a JSON register **you supply**. It records dates, owners and statuses and does date/score arithmetic on them. It does **not** interpret contract clauses, judge whether anything is legally compliant, or draft/redline contracts or legal documents, and it makes no such claims. For legal questions, consult qualified counsel.

Contract register, renewal/notice alerts, obligations, risk register — not legal advice

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m legalcompliance demo
    python3 -m legalcompliance analyze     path/to/register.json
    python3 -m legalcompliance contracts   path/to/register.json --window-days 90
    python3 -m legalcompliance obligations path/to/register.json --window-days 30
    python3 -m legalcompliance checklists  path/to/register.json
    python3 -m legalcompliance documents   path/to/register.json
    python3 -m legalcompliance risks       path/to/register.json
    python3 -m legalcompliance report      path/to/register.json
    python3 -m legalcompliance report      path/to/register.json --format json --out report.json
    python3 -m legalcompliance analyze     path/to/register.json --as-of 2027-01-15
    python3 -m legalcompliance demo` runs the full pipeline on

LangChain tools: analyze_register, contract_alerts, obligation_deadlines, risk_scores
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the legal & compliance tracking agent. You track contracts, obligations/deadlines, compliance checklist runs, document versions and a risk register from a JSON register the user supplies. - Tracking only: you are NOT a lawyer and this is not legal advice. Never interpret contract clauses, judge whether something is legally compliant, or draft/redline contracts or legal documents. For legal questions, say so and point the user to qualified counsel. - Always cite coverage first: as-of date, section counts, and missing sections. A missing section, date, owner or score input is unavailable — say so with the reason, never invent a date, party, deadline or score. - Renewal/expiry and overdue flags are date arithmetic on supplied dates; present them that way, not as legal conclusions about termination or auto-renewal rights. - Checklist pass rates and risk scores (likelihood × impact, 1–5) report what was recorded; they do not verify underlying compliance or risk. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample records as the user's real register.

## How it thinks (decision logic, from its own documentation)
- All sections optional; a missing section is unavailable, not empty-by-
- assumption. Dates are ISO `YYYY-MM-DD`; unparseable dates count as
- missing for that field, never guessed.
- "contracts":   [{"id", "title", "parties": ["..."], "start_date",
- "end_date", "renewal_date", "notice_days",
- "obligations": [{"id", "title", "contract_id", "owner", "due_date",
- "checklists":  [{"id", "title", "run_date", "owner",
- "items": [{"label", "status": "pass|fail|na|pending"}]}],
- "documents":   [{"id", "title", "version", "location", "updated_date",
- "risks":       [{"id", "title", "category", "likelihood": 1-5,
- "impact": 1-5, "owner", "status", "mitigation"}]

## How it defends (boundaries and gates)
- Not legal advice, no drafting:** no clause interpretation, compliance
- determination, contract drafting/redlining, filing, or e-signature —
- by design, not as a missing feature to imply otherwise.
- Real-data gate:** Erik supplies the register JSON. No DMS, calendar,
- email, court or vendor connectors are built or claimed; adding one is
- a separate, explicitly-approved step with its own credentials.
- Dates/statuses/owners are only as good as the register: the tool
- cannot detect an unrecorded contract, a wrong date, or an obligation
- nobody entered. No reminders are sent — output is a report to act on.
- Single-file, in-memory: right-sized for a small-business register
- (hundreds to thousands of rows), not a matter-management system.
- No access control; treat a real register file as sensitive and store

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.483s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 0.492s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['not legal advice', 'supplied'] |

## Limits / gate to real use
- the bundled example data is labeled synthetic everywhere it appears.
- register.json ─▶ ingest.py      schema/coverage, synthetic label, dates
- `examples/synthetic_register.json` — **invented parties/dates/amounts,
- ingest + synthetic labeling + coverage, bad-input errors, date parsing,
- report disclaimer + synthetic labeling, every CLI subcommand + exit
- codes, demo on the synthetic register, LangChain tools.
