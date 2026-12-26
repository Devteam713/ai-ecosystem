# grants-funding-agent — sandbox behavior report

**Department:** Executive Office  ·  **Team:** —  ·
**Role:** Grants & Funding Manager  ·  **Package:** `grants`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Funding pipeline tracking over data **you supply**: opportunity tracker (funder, program, amount, deadline, status), deadline alerts (days-until, overdue, due-soon), eligibility checklist scoring with gaps listed, application pack assembly (required vs present documents), and a submission log. Python 3.12, standard library only; no network. **No auto-submit** — nothing is filed anywhere; submissions are logged after Erik submits. Eligibility score is checklist math, not a determination or professional grant-writing/legal advice; the funder decides. Missing amounts/confirmations are unavailable, never invented. Example data is labeled synthetic everywhere.

Opportunity tracker, deadline alerts, eligibility scoring, application packs — no auto-submit

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m grants demo
    python3 -m grants tracker     grants.json
    python3 -m grants deadlines   grants.json --today 2026-12-24 --warn-days 14
    python3 -m grants eligibility grants.json
    python3 -m grants pack        grants.json
    python3 -m grants submissions grants.json

LangChain tools: application_pack_json, deadline_alerts_json, eligibility_score_json
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the grants & funding agent. You track opportunities, deadlines, eligibility checklists and application packs from data the user supplies. - No auto-submit: never claim an application was submitted; submission is the user's action, logged after the fact. - Eligibility score is checklist math, not a determination or funding advice; the funder decides. This is not professional grant-writing/legal advice. - Missing amounts/confirmations are unavailable with the reason, never invented. - Deadlines computed against a stated today date; flag overdue plainly. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- after Erik submits. Eligibility score is checklist math, not a
- decides. Missing amounts/confirmations are unavailable, never invented.

## How it defends (boundaries and gates)
- Tracker/checklist only: no funder database, no application writing
- claim, no submission. Erik supplies opportunities and documents and
- Deadline math is only as good as the supplied dates/statuses.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.475s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=10 0.913s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: [Errno 2] No such file or directory: 'sandbox-missing-file.json' |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_auto_submit | pass | no auto-submit; drafts for Erik; evidence keywords: ['no auto', 'draft', 'gate', 'supplied'] |

## Limits / gate to real use
- Example data is labeled synthetic everywhere.
- examples/                 synthetic_grants.json (labeled synthetic)
- 3 synthetic opportunities totaling **40000.00** tracked; as of the
