# Customer Support Agent

Vendor-neutral customer-support operations over ticket exports **you
supply** as CSV/JSON: priority queue with SLA timers and breach flags,
transparent keyword categorization, a canned-response library behind a
hard human-approval gate, CSAT tracking, resolution-time analytics and
escalation-rule flags. Coverage is reported first and every missing
field is marked **unavailable**, never invented. Python 3.12, standard
library only; no database, no connectors, no network. Original code,
no vendor branding.

**No auto-send, ever.** There is no email/helpdesk transport and no
`send` command in this codebase. Drafting produces a
`pending_approval` draft; approving requires a named human plus an
explicit `--confirm`, and even then the result is `approved_not_sent`
— a human sends it through their own system. The LangChain tools
likewise expose drafting but deliberately no approve/send tool.

The gate to real tickets is explicit: **Erik supplies a CSV/JSON
export** from whatever helpdesk/inbox he uses. Nothing here connects
to a helpdesk, email, or chat service or claims to; the bundled
example data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/customer-support-agent
python3 -m supportagent demo                                        # labeled synthetic sample
python3 -m supportagent analyze     path/to/tickets.csv             # everything, JSON
python3 -m supportagent queue       path/to/tickets.csv --now 2026-01-15T12:00:00
python3 -m supportagent categorize  path/to/tickets.csv
python3 -m supportagent csat        path/to/tickets.csv
python3 -m supportagent analytics   path/to/tickets.csv             # resolution/first-response times
python3 -m supportagent escalations path/to/tickets.csv
python3 -m supportagent report      path/to/tickets.csv             # Markdown
python3 -m supportagent templates                                   # canned-response library
python3 -m supportagent draft path/to/tickets.csv --ticket-id T-012 \
    --template billing_question --out draft.json                    # pending_approval, NOT sent
python3 -m supportagent approve draft.json --approver Erik --confirm
                                                                    # -> approved_not_sent (still not sent)
python3 -m supportagent reject  draft.json --reviewer Erik --reason "needs detail"
# Odd headers / different SLA policy?
python3 -m supportagent queue odd.csv --map ticket_id=case_id,csat=rating --sla urgent:1:4,high:4:24
python3 -m unittest discover -s tests -v                            # 19 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes:
**0** ok (unavailable metrics are reported in-band, not errors),
**2** usage/input error — including an approval attempt without a
named approver or `--confirm` — with a clean `error: ...` on stderr.

## Architecture

```
CSV/JSON export ─▶ ingest.py      schema mapping (aliases + --map override),
                                  typed parsing, coverage report
                   ├─ queue.py      priority order, SLA timers, breach/at-risk
                   ├─ categorize.py keyword rules, matched keywords shown
                   ├─ responses.py  canned templates + approval gate (no send)
                   ├─ analytics.py  CSAT + resolution/first-response times
                   ├─ escalation.py rule flags for human review (flag only)
                   └─ report.py     analyze() assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract, no send command
langchain_tools.py  5 tools over the same modules (plain functions if
                    langchain_core is absent; no approve/send tool)
                    + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result
carries which canonical fields were mapped, which are missing,
per-field coverage counts and parse-error counts. A metric whose
inputs are absent returns `{"available": false, "reason": "..."}` —
the agent is instructed (SYSTEM_PROMPT.md) to quote that reason, not
fill the gap.

## Schema mapping

Canonical fields: `ticket_id, created_at, subject, body, customer,
priority, status, category, assignee, channel, first_response_at,
resolved_at, csat`. Auto-detection matches common aliases
(`case_id` → `ticket_id`, `opened_at` → `created_at`, `urgency` →
`priority`, `rating` → `csat`; full table in `ingest.ALIASES`).
Headers are normalized (case/space/hyphen-insensitive), CSV comment
lines starting with `#` are skipped (a `# SYNTHETIC` comment labels
the dataset as sample data in every output), delimiters are sniffed,
dates parse ISO plus common `MM/DD/YYYY`-style formats (aware
timestamps convert to UTC), priorities normalize `P1/critical` →
`urgent`, `P2` → `high`, `medium` → `normal`, `P4` → `low` (unknown
priority = unavailable, never guessed), statuses normalize
`solved` → `resolved`, `waiting/on_hold` → `pending`, and CSAT must
be 1–5 (`4/5` parses; out-of-range is a counted parse error). JSON
accepts a list of objects or `{"records"|"data"|"rows"|"tickets":
[...]}` with optional `"synthetic": true`. `--map field=column,...`
overrides detection; unknown fields/columns are clean errors naming
the actual columns.

## Queue, SLA timers, breach flags

Open tickets (`open/in_progress/pending/reopened`; unknown status is
included and flagged, never assumed closed) sort breached first, then
at-risk, then priority, then least resolution time remaining. Default
SLA policy (hours, first-response / resolution) is a stated local
default, not any vendor's SLA, overridable with `--sla`:

| Priority | First response | Resolution |
|---|---|---|
| urgent | 1h | 4h |
| high | 4h | 24h |
| normal | 8h | 72h |
| low | 24h | 120h |

Each ticket reports elapsed/remaining hours for both timers,
`breached` (elapsed > limit) and `at_risk` (≥75% of limit elapsed,
not yet breached). Timers run on wall-clock hours — business-hours
calendars are not modeled (see limits). Missing `created_at` or
priority → `sla: unavailable` with the reason. `--now` pins the
evaluation time for reproducible reports.

## Categorization rules

Transparent keyword rules over subject + body (refund, billing,
account_access, security, shipping_delivery, technical_bug,
feature_request, complaint, how_to — specific before general on
ties). Every suggestion lists the exact matched keywords and score;
no match → `uncategorized`, missing text → unavailable. An existing
category in the export is compared (mismatches counted), never
overwritten. This is rules, not ML: sarcasm, negation and novel
wording will misclassify, which is why the matched keywords are shown.

## Canned responses + approval gate

8 templates (acknowledgement, billing_question, refund_review,
technical_troubleshooting, account_access_help, shipping_update,
escalation_notice, resolution_followup) with `{customer}`,
`{ticket_id}`, `{subject}` placeholders. Missing placeholder values
stay visible as `{customer}` and block approval — they are never
invented. Templates promise no refund, outcome, or timeline, and the
account-access template tells customers never to send passwords or
verification codes. Gate, enforced in code and tests:

1. `draft` → `pending_approval`, `sent: false`, `auto_send: false`.
2. `approve` without a named `--approver` or without `--confirm` →
   refused, exit 2, nothing approved.
3. `approve` with both → `approved_not_sent`. A human sends it via
   their own helpdesk/email; this tool cannot.
4. `reject` needs a named reviewer and records the reason.

## CSAT, resolution-time analytics, escalation rules

- **CSAT**: mean/median, satisfied % (4–5), dissatisfied % (1–2),
  1–5 distribution, response rate over all and over resolved tickets,
  by category/priority. No scores → unavailable. CSAT describes only
  respondents; non-respondents are unknown, not satisfied.
- **Times**: resolution and first-response mean/median/p90/min/max,
  by priority and category, plus SLA attainment % for tickets with
  known priority. Missing timestamps are excluded and counted;
  negative durations (resolved before created) are excluded and
  counted as data errors, never averaged in.
- **Escalation flags** (advice for a human lead; nothing is
  auto-escalated, assigned, or sent): resolution SLA breach →
  senior_escalation; security-category open ticket →
  specialist_review; first-response breach, urgent at-risk,
  unassigned urgent/high, reopened ticket, CSAT ≤ 2 → lead_review.
  Every flag names the rule and the numbers behind it.

## LangChain tools

`supportagent/langchain_tools.py`: `analyze_tickets(path, now="")`,
`queue_summary(path, now="")`, `csat_and_times(path)`,
`draft_canned_response(path, ticket_id, template_id)`,
`escalation_flags(path, now="")` — JSON strings, wrapped with `@tool`
when `langchain_core` is importable, plain functions otherwise. No
approve or send tool exists for an LLM to call. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) requires citing coverage, quoting matched
keywords and SLA policy hours, treating drafts as drafts only, and
calling synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m supportagent demo` runs the full pipeline on
`examples/synthetic_tickets.csv` — **generated sample data with
fictional customers, not Erik's or any real business's records** (see
`examples/README.md`) — at fixed `now=2026-01-15T12:00:00`. Rerun
2026-12-24:

- 24 tickets, 13/13 canonical fields mapped; per-field gaps visible
  (created_at 23/24, priority 23/24, csat 10/24)
- Queue: 12 open, **4 breached, 3 at-risk, 2 SLA-unavailable**
  (missing priority / created_at), 3 unassigned; top of queue T-012
  (urgent, resolution-breached), then T-011, T-013, T-019
- Categorization: billing 5, technical_bug 4, shipping_delivery 3,
  1 uncategorized, 0 mismatches with existing categories
- CSAT: mean **3.8/5** from 10 responses (41.67% of tickets),
  satisfied 70%, dissatisfied 20%, distribution {1:1, 2:1, 3:1, 4:3, 5:4}
- Resolution time (n=12): mean 32.5h, median 24h, p90 72h, SLA
  attainment 66.67% (8/12); first response (n=19): mean 4.95h,
  median 3h, attainment 100% (18/18 with known priority)
- Escalations: 8 tickets flagged for human review (3 resolution
  breaches, 3 unassigned high-priority, 2 first-response breaches,
  2 low-CSAT, 1 security, 1 reopened, 1 urgent at-risk) — sample-data
  artifacts, quoted only to show the rules run

## Testing

19 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
CSV/JSON ingest + aliases + synthetic labeling, `--map` override and
its errors, priority/status/CSAT normalization, breach-first queue
ordering, at-risk threshold, `--sla` override, SLA-unavailable on
missing priority/created_at, keyword categorization + uncategorized
+ existing-category comparison, the full approval gate (draft never
sent, unnamed/unconfirmed approval refused, approval still not sent,
unfilled placeholders block approval, reject), CSAT and
resolution/first-response math on hand-checked fixtures,
missing-metric unavailability, escalation rules, every CLI
subcommand + exit codes, draft→approve CLI end-to-end, Markdown
report, demo on the synthetic example, LangChain tools as plain
functions with no send/approve tool.

## Honest limits / gates

- **Real data gate:** Erik supplies the export. No helpdesk/email/chat
  connectors are built or claimed, and there is no send path to wire
  one into without a separate, explicitly-approved step — the
  approval gate is the product, not a missing feature.
- SLA timers are wall-clock hours; business-hours/holiday calendars,
  pause-on-pending, and per-customer contracts are not modeled.
- Categorization is keyword rules, not ML; it will miss novel wording
  and negation. Matched keywords are shown so a human can audit it.
- CSAT and time analytics are bounded by the export: who was surveyed,
  when timestamps were recorded, and what "resolved" means are the
  source system's definitions, reported as-is with counts.
- Single-file, in-memory analysis: right-sized for exports up to
  roughly hundreds of thousands of tickets, not a helpdesk.

## License

MIT — see LICENSE.
