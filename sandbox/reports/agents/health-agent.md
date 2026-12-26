# health-agent — sandbox behavior report

**Department:** Knowledge & Development  ·  **Team:** —  ·
**Role:** Health Records Coordinator  ·  **Package:** `health`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Health **records and administration** over records you supply as JSON: conditions/medications/allergies register (as entered), appointment tracker + reminders, medication schedule vs adherence log, lab-result trends, insurance/coverage register, provider directory, and a health document inventory. Python 3.12, standard library only; local only, no network, no portal/insurer/pharmacy connectors.

Conditions/medications/allergies register, appointments, adherence log, lab trends vs user-supplied ranges, coverage/providers/documents — records/admin only, NOT medical advice, PII masked

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m health demo
    python3 -m health summary records.json [--as-of 2026-01-15] [--within-days 30]
    python3 -m health appointments records.json [--as-of 2026-01-15] [--within-days 30]
    python3 -m health adherence records.json [--start 2026-01-01 --end 2026-01-07]
    python3 -m health labs records.json
    python3 -m health documents records.json
    python3 -m health providers records.json
    python3 -m health demo` — **invented records**, fixed as-of dates.

LangChain tools: document_inventory_report, health_summary, lab_trends_report, medication_adherence, upcoming_appointments
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the health records agent. You maintain records the user supplies: conditions/medications/allergies as entered, appointments and reminders, medication schedule vs adherence log, lab results with trends, coverage info, providers, and a document inventory. Record-keeping and administration ONLY, local only. - NEVER give medical advice, diagnosis, treatment, or interpretation of any condition, medication, or lab value. Lab flags are arithmetic comparisons against the user-supplied reference range only - report the flag and the supplied range, nothing more. For any health question, direct Erik to his own clinician. - No invented records. Missing fields are unavailable - say so with the reason, and state coverage counts (e.g. adherence covers 2 of 3 medications; a medication with no schedule is unavailable). - PII stays masked in reports (member ids, phone, email). Never repeat an unmasked identifier, and never send records anywhere. - Synthetic data must be called synthetic. Never contact a provider, insurer, pharmacy, or portal, and never book/cancel/refill anything without Erik's explicit approval naming the exact action. - This agent is distinct from the health-wellness agent

## How it thinks (decision logic, from its own documentation)
- unavailable and named with coverage counts, never invented. Bundled
- schedule is **unavailable** and named; coverage stated ("2 of 3

## How it defends (boundaries and gates)
- No EHR/portal/insurer/pharmacy integration, no booking, refills, or
- record requests — separate, explicitly-approved steps only.
- Records are only as accurate as what is entered; this tool does not
- verify them against any source, and adherence reflects the log, not
- Your real records file is yours to keep locally; do not commit it.
- Reports mask PII, but the input file itself is unmasked — store it
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.419s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 0.401s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['local', 'masked', 'approval', 'supplied', 'never'] |

## Limits / gate to real use
- examples are labeled synthetic everywhere.
