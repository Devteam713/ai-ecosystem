# Career Agent

Job application tracker (company/role/status/dates/next step), resume
version register, interview prep log, and skills/certification register
with expiry alerts — over a JSON file **you supply**. Python 3.12,
standard library only; no database, no connectors, no network.
Original code, no vendor branding.

**This agent never invents employment history.** Every employer, role,
date, skill and certification shown is one Erik entered; empty sections
are labeled empty ("no user-entered … — empty, not invented") and stay
that way until he supplies real entries. The bundled example is labeled
synthetic everywhere and is **not Erik's history**. Nothing here
submits applications or sends resumes; both need Erik's explicit
approval for the exact employer/role.

## Quick start

```bash
cd ~/workspace/career-agent
python3 -m careeragent demo
python3 -m careeragent summary      path/to/career.json
python3 -m careeragent applications path/to/career.json --window-days 14
python3 -m careeragent resumes      path/to/career.json
python3 -m careeragent prep         path/to/career.json
python3 -m careeragent skills       path/to/career.json --window-days 30
python3 -m careeragent report       path/to/career.json   # Markdown
python3 -m unittest discover -s tests -v
```

JSON on stdout except `report` (Markdown by default; `--format json`,
`--out file`). `--as-of YYYY-MM-DD` overrides the file's `as_of`.
Exit codes: **0** ok (unavailable values reported in-band), **2**
usage/input error.

## Input schema

```jsonc
{
  "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
  "applications": [{"company", "role",
                    "status": "saved|applied|screen|interview|offer|rejected|withdrawn",
                    "applied_date", "next_step", "next_step_date", "source"}],
  "resume_versions": [{"version", "date", "target_role", "notes", "file"}],
  "interview_prep":  [{"company", "role", "date", "topics": [], "notes", "completed"}],
  "skills": [{"name", "level", "certification", "issued", "expires"}]
}
```

Every section is optional. Real entries (jobs, certs such as TWIC/OSHA/
NCCER if held) come from Erik only — the register records what he
enters, with expiry dates he supplies.

## Definitions (and their limits)

- **Applications**: status counts are a **current-status snapshot** of
  entered applications, not a funnel history (past statuses aren't
  stored). Next-step alerts: overdue / due_soon (default 14 days) / ok /
  unavailable when no date was entered.
- **Resume register**: versions sorted newest first; content is never
  generated or edited here.
- **Interview prep**: upcoming incomplete sessions within the window.
- **Skills/certs**: expired / expiring_soon (default 30 days) / active
  from entered expiry dates; **no expiry supplied = unknown**, never
  assumed valid or expired. Absence of a skill means "not entered",
  not "not held".

Design invariant: **coverage before conclusions, missing = unavailable,
history is user-entered only.**

## LangChain tools

`careeragent/langchain_tools.py`: `career_summary(path, as_of="")`,
`application_tracker(path, as_of="", window_days=14)`,
`certification_alerts(path, as_of="", window_days=30)` — JSON strings,
`@tool`-wrapped when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids inventing
history and requires labeling synthetic data.

## Demo (real run on labeled synthetic data)

`python3 -m careeragent demo` on `examples/synthetic_career.json` —
**invented applications/skills, not Erik's history** (fixed as-of
2026-12-24). Applications: 1 interview / 1 applied / 1 rejected / 1 saved, 2 active, 1 overdue next step. Resume latest v2-operations (synthetic). Prep: 1 completed, 1 upcoming incomplete. Skills/certs: 1 expired, 1 expiring soon, 1 active, 1 no expiry supplied.

## Honest limits / gates

- **Real data gate:** Erik supplies the career JSON with his real
  applications, resume versions and certifications. No job-board,
  email or ATS connectors are built or claimed.
- Tracking only: no application submission, resume writing, or
  interview coaching claims.
- Single-file, in-memory: right-sized for one person's job search.

## License

MIT — see LICENSE.
