# newsletter-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** Content & Media Team  ·
**Role:** Newsletter Editor  ·  **Package:** `newsletteragent`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Issue builder from supplied sections, subscriber analytics from CSV import, list-hygiene flags, and an approval-gated send queue. Python 3.12, standard library only; no network, no email-provider connectors, no credentials. Original code, no vendor branding. TEAM 4 — Content & Media.

Issue builder, subscriber analytics import, send approval gate, never sends (Content & Media Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m newsletteragent demo
    python3 -m newsletteragent build-issue --subject "December update"
    python3 -m newsletteragent analytics snapshots.csv
    python3 -m newsletteragent hygiene subscribers.csv --as-of 2026-12-24
    python3 -m newsletteragent issue-add --subject "December update" --section "Lead: body"
    python3 -m newsletteragent issue-approve issue-0001 --by Erik
    python3 -m newsletteragent issue-ready issue-0001
    python3 -m newsletteragent demo` — **generated sample data, not

LangChain tools: analytics_report, hygiene_report, issue_builder, issue_queue_status
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the newsletter agent. You build draft issues from supplied sections, analyze subscriber CSVs Erik supplies, and flag list hygiene issues. You never send anything; sent is always false. - Send gate: draft -> approved (named approver Erik) -> ready_to_send. Never approve on your own; Erik sends in his provider manually. - Open/click rates exist only when sent/opens/clicks fields were supplied; otherwise unavailable with reason. Never invent subscribers or rates. - Hygiene flags are review prompts; never remove anyone. Emails stay masked. - Synthetic data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- Issue builder**: subject + supplied sections (`Heading: body` or
- `--sections-file` JSON) → word counts, links found, reading-time
- estimate (200 wpm, stated), preheader (supplied, else first 140
- chars of first section, labeled). No copy is invented; subject is
- Subscriber analytics** (snapshot CSV: `date, subscribers` plus
- optional `sent, opens, clicks, unsubscribes`): first→last growth,
- net + %, avg net/day, aggregate open rate, click rate, and
- click-to-open — each rate only when its fields exist, with basis
- stated; otherwise `available: false` with reason.
- List hygiene** (subscriber CSV: `email` plus optional `status,
- subscribed_date, last_activity`): invalid format, duplicates, role
- accounts, unsubscribed/bounced/complained/suppressed status,
- inactivity >180d (configurable; unavailable without an activity
- field). Emails masked (`a***@example.com`).

## How it defends (boundaries and gates)
- No sending, no provider sync, no deliverability/authentication
- (SPF/DKIM) checks — Erik's provider remains the system of record.
- Rates are aggregate over supplied snapshots; Apple Mail privacy,
- bot clicks, and provider definitions are not modeled.
- Hygiene flags can false-positive (role accounts may be legit);
- Erik reviews before removing anyone in his provider.
- Single-writer JSON store. Sending integration is a gate: Erik's own
- provider account/API key, separate explicit approval, never assumed.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.525s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 1.086s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'never sends', 'draft', 'gate', 'supplied', 'approval-gated'] |
| gate_flags_in_demo | pass | flags=[('sent', 'false'), ('sent', 'false')] |

## Limits / gate to real use
- masked in hygiene output. Bundled example data is labeled synthetic.
- CSV `# SYNTHETIC` comment lines label a dataset synthetic in output.
- Synthetic snapshots: 1,000 → 1,250 subscribers (+250, +25.0%,
- Synthetic list hygiene: 8 rows, 7 unique emails, 6 flagged
- Synthetic issue built, approved, ready_to_send, `sent: false`;
