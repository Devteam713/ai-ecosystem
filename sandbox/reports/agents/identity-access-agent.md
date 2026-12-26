# identity-access-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** —  ·
**Role:** Identity & Access Manager  ·  **Package:** `identityaccess`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Defensive account-hygiene audits over account **references** you supply (CSV/JSON exports or a local register): MFA coverage, privileged access review cycles, dormant accounts, orphaned/shared account flags, and access recertification campaigns with approve/revoke tracking. Coverage is reported first and every missing field is marked **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Access register (references only), MFA audit, privileged reviews, dormant/orphaned flags, recertification

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m identityaccess demo
    python3 -m identityaccess audit      path/to/accounts.csv
    python3 -m identityaccess mfa        path/to/accounts.csv
    python3 -m identityaccess dormant    path/to/accounts.csv --days 90 --as-of 2026-12-24
    python3 -m identityaccess privileged path/to/accounts.csv --interval-days 90
    python3 -m identityaccess orphans    path/to/accounts.csv
    python3 -m identityaccess report     path/to/accounts.csv
    python3 -m identityaccess report     path/to/accounts.csv --format json --out report.json
    python3 -m identityaccess mfa odd.csv --map mfa_enabled=has_2fa,account_id=principal
    python3 -m identityaccess register add --register register.json
    python3 -m identityaccess register list --register register.json --privileged-only
    python3 -m identityaccess campaign create --register register.json
    python3 -m identityaccess campaign decide --register register.json
    python3 -m identityaccess campaign status --register register.json
    python3 -m identityaccess demo` runs the full audit on

LangChain tools: _as_of, _run, access_report, audit_access, dormant_accounts, mfa_coverage
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the Identity & Access agent, a defensive tool for authorized account hygiene over account REFERENCES the user supplies (CSV/JSON exports or the local register).

## How it thinks (decision logic, from its own documentation)
- Canonical fields: `account_id, username, system, owner, owner_status,
- account_type, privileged, shared, mfa_enabled, mfa_method, last_login,
- created_at, status, reviewer, last_review`. Auto-detection matches
- common aliases (`app/application` → `system`, `2fa_enabled/mfa` →
- `mfa_enabled`, `is_admin` → `privileged`, `last_sign_in` → `last_login`,
- `manager/certifier` → `reviewer`; full table in `ingest.ALIASES`).
- Headers are normalized (case/space/hyphen-insensitive), CSV comment
- lines starting with `#` are skipped (a `# SYNTHETIC` comment labels the
- dataset as sample data in every output), delimiters are sniffed, dates
- parse ISO plus common `MM/DD/YYYY`-style formats, booleans parse
- true/false/yes/no/enabled/disabled (anything else = unknown, never
- guessed). JSON accepts a list of objects or
- `{"records"|"data"|"rows"|"accounts": [...]}`. `--map field=column,...`
- overrides detection; unknown fields/columns are clean errors naming the

## How it defends (boundaries and gates)
- Account references only.** This agent never accepts, stores, or
- echoes passwords, tokens, API keys, private keys, seeds, OTPs, or any
- other secret/credential value. Input is scanned before use
- (`identityaccess/secrets_guard.py`): credential-named fields
- (`password`, `api_key`, `token`, `private_key`, `seed`, …) and
- secret-shaped values (PEM private keys, AWS/GitHub/OpenAI/Slack key
- shapes, JWTs, bearer tokens, `0x`+64-hex keys, credential assignments,
- URL-embedded credentials, long high-entropy tokens) are **refused
- outright** — the whole file/register entry is rejected and the error
- names only the field, row, and pattern kind, never the value. If a
- real secret was supplied, remove it from the export and rotate it;
- No identity-provider connection.** Nothing logs in, tests
- credentials, or changes access. Recertification approve/revoke entries
- are tracking records; an authorized admin executes decisions in the

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.569s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=19 0.932s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['defensive', 'authorized', 'supplied'] |

## Limits / gate to real use
- references only. The bundled example data is labeled synthetic
- lines starting with `#` are skipped (a `# SYNTHETIC` comment labels the
- requires citing coverage/missing fields, and requires calling synthetic
- data synthetic every time its numbers are quoted.
- `examples/synthetic_accounts.csv` — **generated sample data, not real
- synthetic ingest + alias/JSON mapping, credential-field refusal and
- Markdown report boundary + synthetic label, CLI demo + secret exit
