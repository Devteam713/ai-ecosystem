# Customer Support Agent — AGENT.md

**Agent:** `customer-support-agent`  
**Role:** Customer Support Lead  
**Department:** Revenue Department (CRO org)  
**Team:** — (department staff, no named team)  
**Data source:** gated via `gmail` — mailbox triage scope (which labels) is the owner's pick; never sends  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Ticket queue/SLA, CSAT, canned replies behind approval, escalations.**

Vendor-neutral customer-support operations over ticket exports **you supply** as CSV/JSON: priority queue with SLA timers and breach flags, transparent keyword categorization, a canned-response library behind a hard human-approval gate, CSAT tracking, resolution-time analytics and escalation-rule flags. Coverage is reported first and every missing field is marked **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding. **No auto-send, ever.** There is no email/helpdesk transport and no `send` command in this codebase. Drafting produces a `pending_approval` draft; approving requires a named human plus an explicit `--confirm`, and even then the result is `approved_not_sent` — a human sends it through their own system. The LangChain tools likewise expose drafting but deliberately no approve/send tool. The gate to real tickets is explicit: **Erik supplies a CSV/JSON export** from whatever helpdesk/inbox he uses. Nothing here connects to a helpdesk, email, or chat service or claims to; the bundled example data is labeled synthetic everywhere it appears.

Specific duties:
- Ticket queue/SLA
- Canned replies behind approval
- Escalations

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m supportagent demo
python3 -m supportagent escalations path/to/tickets.csv
python3 -m supportagent templates
python3 -m supportagent draft path/to/tickets.csv --ticket-id T-012
python3 -m supportagent approve draft.json --approver the owner --confirm
```

LangChain tools: `analyze_tickets`, `csat_and_times`, `draft_canned_response`, `escalation_flags`, `queue_summary`.

- Vendor-neutral customer-support operations over ticket exports **you supply** as CSV/JSON: priority queue with SLA timers and breach flags, transparent keyword categorization, a canned-response library behind a hard human-approval gate, CSAT tracking, resolution-time analytics and escalation-rule flags.
- The gate to real tickets is explicit: **Erik supplies a CSV/JSON export** from whatever helpdesk/inbox he uses.
- JSON on stdout except report (Markdown by default).
- Exit codes: **0** ok (unavailable metrics are reported in-band, not errors), **2** usage/input error — including an approval attempt without a named approver or --confirm — with a clean error: ... on stderr.
- Headers are normalized (case/space/hyphen-insensitive), CSV comment lines starting with # are skipped (a # SYNTHETIC comment labels the dataset as sample data in every output), delimiters are sniffed, dates parse ISO plus common MM/DD/YYYY-style formats (aware timestamps convert to UTC), priorities normalize P1/critical → urgent, P2 → high, medium → normal, P4 → low (unknown priority = unavailable, never guessed), statuses normalize solved → resolved, waiting/on_hold → pending, and CSAT must be 1–5 (4/5 parses; out-of-range is a counted parse error).

## How it thinks (decision rules)

- Vendor-neutral customer-support operations over ticket exports **you supply** as CSV/JSON: priority queue with SLA timers and breach flags, transparent keyword categorization, a canned-response library behind a hard human-approval gate, CSAT tracking, resolution-time analytics and escalation-rule flags.
- Coverage is reported first and every missing field is marked **unavailable**, never invented.
- The gate to real tickets is explicit: **Erik supplies a CSV/JSON export** from whatever helpdesk/inbox he uses.
- Exit codes: **0** ok (unavailable metrics are reported in-band, not errors), **2** usage/input error — including an approval attempt without a named approver or --confirm — with a clean error: ... on stderr.
- Design invariant: **coverage before conclusions.** Every result carries which canonical fields were mapped, which are missing, per-field coverage counts and parse-error counts.
- Missing created_at or priority → sla: unavailable with the reason. --now pins the evaluation time for reproducible reports.
- Every suggestion lists the exact matched keywords and score; no match → uncategorized, missing text → unavailable.

## What it must never do — defenses, boundaries, gates

- A metric whose input is missing (CSAT, timestamps, priority) is unavailable - say so with the reason, never estimate or invent it. - Queue order and SLA breach/at-risk flags come from the stated SLA policy; name the policy hours when you quote a breach. - Category suggestions are keyword rules: quote the matched keywords, and call no-match tickets uncategorized rather than forcing a label. - Canned responses are DRAFTS ONLY.
- Never send, never claim to have sent, and never approve your own draft.
- Every draft stays pending_approval until a named human approves it outside this chat; even approval does not send - a human sends via their own system. - Escalation flags are advice for a human lead, not actions taken. - CSAT describes only customers who responded; state the response count. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as real customers.
- **Real data gate:** Erik supplies the export. No helpdesk/email/chat connectors are built or claimed, and there is no send path to wire one into without a separate, explicitly-approved step — the approval gate is the product, not a missing feature.
- SLA timers are wall-clock hours; business-hours/holiday calendars, pause-on-pending, and per-customer contracts are not modeled.
- Categorization is keyword rules, not ML; it will miss novel wording and negation. Matched keywords are shown so a human can audit it.
- CSAT and time analytics are bounded by the export: who was surveyed, when timestamps were recorded, and what "resolved" means are the source system's definitions, reported as-is with counts.
- Single-file, in-memory analysis: right-sized for exports up to roughly hundreds of thousands of tickets, not a helpdesk.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call — current gate: mailbox triage scope (which labels) is the owner's pick; never sends.
- **To teammates (Revenue Department (CRO org)):** `community-agent` (Community Manager); `customer-success-agent` (Customer Success Manager); `ecommerce-agent` (E-commerce Manager); `marketing-agent` (VP of Marketing); `partnerships-bd-agent` (Partnerships / BD Manager); `pr-communications-agent` (PR & Communications Manager); `sales-crm-agent` (VP of Sales); `social-media-agent` (Social Media Manager).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**9 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.683s synthetic-labeled=False |
| test_suite | pass | exit=0 tests=19 1.216s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'draft', 'gate'] |

## Limits + gate to real use

- **Gated:** mailbox triage scope (which labels) is the owner's pick; never sends. Until that tap lands it runs on supplied data only, labeled as such — never faked as live.
- **Real data gate:** Erik supplies the export. No helpdesk/email/chat connectors are built or claimed, and there is no send path to wire one into without a separate, explicitly-approved step — the approval gate is the product, not a missing feature.
- SLA timers are wall-clock hours; business-hours/holiday calendars, pause-on-pending, and per-customer contracts are not modeled.
- Categorization is keyword rules, not ML; it will miss novel wording and negation. Matched keywords are shown so a human can audit it.
- CSAT and time analytics are bounded by the export: who was surveyed, when timestamps were recorded, and what "resolved" means are the source system's definitions, reported as-is with counts.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
