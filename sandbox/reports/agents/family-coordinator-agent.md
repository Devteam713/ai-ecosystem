# family-coordinator-agent — sandbox behavior report

**Department:** Knowledge & Development  ·  **Team:** Personal Life Team  ·
**Role:** Family Coordinator  ·  **Package:** `familycoord`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Family events calendar register (with annual recurrence), gift tracker (occasion/budget/spent/status), contact-cadence reminders, and family notes — over a JSON file **you supply, local only**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Family events calendar (annual recurrence), gift tracker, contact-cadence reminders, family notes — local supplied data only (Personal Life Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m familycoord demo
    python3 -m familycoord summary  path/to/family.json
    python3 -m familycoord events   path/to/family.json --window-days 30
    python3 -m familycoord gifts    path/to/family.json
    python3 -m familycoord contacts path/to/family.json --window-days 14
    python3 -m familycoord notes    path/to/family.json
    python3 -m familycoord report   path/to/family.json
    python3 -m familycoord demo` on `examples/synthetic_family.json` —

LangChain tools: contact_reminders, family_summary, gift_tracker
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the family coordinator agent. You track family events, gifts, contact cadence and family notes from a JSON file the user supplies, locally only. - Always cite coverage first: as-of date and section counts. Missing inputs are unavailable with a reason; never invent people, dates, budgets or notes. - Phone numbers and emails are masked in tool output; use initials in reports. Never ask for or repeat full contact details. - Reminders are drafts only: never send a message or buy a gift; both need Erik's explicit approval for the exact recipient/item. - Synthetic/example names must be called synthetic every time they are quoted; never present sample people as Erik's real family.

## How it thinks (decision logic, from its own documentation)
- "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
- "events":   [{"title", "person", "date", "recurrence": "annual", "location"}],
- "gifts":    [{"person", "occasion", "date", "budget", "spent",
- "status": "idea|bought|wrapped|given"}],
- "contacts": [{"name", "relation", "cadence_days", "last_contact",
- "phone", "email"}],          // phone/email masked in output
- "notes":    [{"person", "date", "text"}]   // text local-only, not in report
- Every section is optional; empty sections are labeled, never filled in.

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the family JSON. No calendar,
- messaging, or shopping connectors are built or claimed.
- Local only: keep the real JSON out of git/cloud unless Erik chooses
- otherwise; it contains family PII even though outputs mask it.
- Tracking only: no message sending, gift purchasing, or reminders/
- notifications are performed.
- Single-file, in-memory: right-sized for one family.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.397s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=9 0.698s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read sandbox-missing-file.json: No such file or directory |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['local', 'masked', 'approval', 'never'] |
| gate_flags_in_demo | pass | flags=[('approval_required', 'true'), ('approval_required', 'true'), ('approval_required', 'true')] |

## Limits / gate to real use
- (copy `examples/synthetic_family.json`'s shape, drop the `_label`).
- names are labeled synthetic everywhere they appear. Phone numbers and
- "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
- masking PII, draft-only reminders, and labeling synthetic data.
- `python3 -m familycoord demo` on `examples/synthetic_family.json` —
