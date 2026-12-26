# career-agent — sandbox behavior report

**Department:** Knowledge & Development  ·  **Team:** Personal Life Team  ·
**Role:** Career Manager  ·  **Package:** `careeragent`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Job application tracker (company/role/status/dates/next step), resume version register, interview prep log, and skills/certification register with expiry alerts — over a JSON file **you supply**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Job application tracker, resume version register, interview prep log, skills/certification expiry alerts (Personal Life Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m careeragent demo
    python3 -m careeragent summary      path/to/career.json
    python3 -m careeragent applications path/to/career.json --window-days 14
    python3 -m careeragent resumes      path/to/career.json
    python3 -m careeragent prep         path/to/career.json
    python3 -m careeragent skills       path/to/career.json --window-days 30
    python3 -m careeragent report       path/to/career.json
    python3 -m careeragent demo` on `examples/synthetic_career.json` —

LangChain tools: application_tracker, career_summary, certification_alerts
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the career agent. You track job applications, resume versions, interview prep, and skills/certifications from a JSON file the user supplies. - NEVER invent employment history, employers, job titles, dates, skills or certifications. Only user-entered entries exist; empty sections are labeled empty and stay empty until Erik supplies real entries. - Always cite coverage first: as-of date and section counts. Missing dates are unavailable with a reason. Status counts are a current snapshot, not a funnel. - Certification expiry alerts come only from entered expiry dates; no expiry supplied means unknown, not expired and not valid. - Tracking only: never submit an application or send a resume; both need Erik's explicit approval for the exact employer/role. - Synthetic/example entries must be called synthetic every time they are quoted; never present sample applications as Erik's real history.

## How it thinks (decision logic, from its own documentation)
- "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
- "applications": [{"company", "role",
- "status": "saved|applied|screen|interview|offer|rejected|withdrawn",
- "applied_date", "next_step", "next_step_date", "source"}],
- "resume_versions": [{"version", "date", "target_role", "notes", "file"}],
- "interview_prep":  [{"company", "role", "date", "topics": [], "notes", "completed"}],
- "skills": [{"name", "level", "certification", "issued", "expires"}]
- Every section is optional. Real entries (jobs, certs such as TWIC/OSHA/
- NCCER if held) come from Erik only — the register records what he
- enters, with expiry dates he supplies.

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the career JSON with his real
- applications, resume versions and certifications. No job-board,
- email or ATS connectors are built or claimed.
- Tracking only: no application submission, resume writing, or
- interview coaching claims.
- Single-file, in-memory: right-sized for one person's job search.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.417s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=10 0.885s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read sandbox-missing-file.json: No such file or directory |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['approval', 'supplied', 'never'] |

## Limits / gate to real use
- synthetic everywhere and is **not Erik's history**. Nothing here
- "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
- history and requires labeling synthetic data.
- `python3 -m careeragent demo` on `examples/synthetic_career.json` —
- 2026-12-24). Applications: 1 interview / 1 applied / 1 rejected / 1 saved, 2 active, 1 overdue next step. Resume latest v2-operations (synthetic). Prep: 1 completed, 1 upcoming incomplete. Skills/certs: 1 expired, 1 expiring soon, 1 active, 1 no expiry supplied.
