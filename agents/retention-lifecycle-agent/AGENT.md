# Retention / Lifecycle Agent — AGENT.md

**Agent:** `retention-lifecycle-agent`  
**Role:** Retention / Lifecycle Manager  
**Department:** Revenue Department (CRO org)  
**Team:** Growth Team  
**Data source:** gated via `stripe` — cohorts need Stripe reauth  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Cohort retention, churn-risk flags, lifecycle segments, approval-gated winback drafts (Growth Team).**

Cohort retention tables, recency/frequency churn-risk flags, lifecycle segments and approval-gated winback **drafts** — over customer activity **you supply** as CSV/JSON. Python 3.12, standard library only; no connectors, no network, **no sending capability**. Missing data is **unavailable**, never invented. Original code, no vendor branding. The gate to real numbers is explicit: **Erik supplies the activity export** (`customer_id, date`, optional `amount`). Bundled examples are labeled synthetic everywhere.

Specific duties:
- Cohort retention
- Churn-risk flags
- Lifecycle segments
- Approval-gated winback drafts (Growth Team)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m retentionagent demo
python3 -m retentionagent lifecycle activity.csv [--as-of 2026-06-15]
```

LangChain tools: `churn_risk_flags`, `cohort_retention`, `lifecycle_segments`, `winback_draft`.

- Cohort retention tables, recency/frequency churn-risk flags, lifecycle segments and approval-gated winback **drafts** — over customer activity **you supply** as CSV/JSON.
- The gate to real numbers is explicit: **Erik supplies the activity export** (customer_id, date, optional amount).
- Exit **0** ok, **2** input error (error: ... on stderr). - **Cohorts**: cohort = first-seen month in the supplied data; retention = share active in cohort month + offset.
- First-seen left-censors customers acquired before the window — stated in output. - **Lifecycle rules** (thresholds stated in every output): dormant = recency > 90d; at_risk = recency > 60d; new = first seen ≤ 30d ago (and not at-risk/dormant); loyal = ≥ 5 activities and recent; else active. --as-of defaults to the max activity date in the data, and the basis is always named. - **Churn risk**: recency/frequency flags with reasons. **No churn probability is estimated** — these are transparent rules, not a model. - **Winback**: template drafts with {{placeholders}} for the at_risk/dormant/new segments.
- Status is draft_pending_approval until a named human passes --approved-by, which only marks it approved_for_manual_send. **sent is always false** — this tool cannot send email/SMS/push; sending is a manual step elsewhere with its own consent/unsubscribe obligations. retentionagent/langchain_tools.py: cohort_retention, lifecycle_segments, churn_risk_flags, winback_draft — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.

## How it thinks (decision rules)

- Cohort retention tables, recency/frequency churn-risk flags, lifecycle segments and approval-gated winback **drafts** — over customer activity **you supply** as CSV/JSON.
- Missing data is **unavailable**, never invented.
- The gate to real numbers is explicit: **Erik supplies the activity export** (customer_id, date, optional amount).
- Exit **0** ok, **2** input error (error: ... on stderr). - **Cohorts**: cohort = first-seen month in the supplied data; retention = share active in cohort month + offset.
- State the as-of date and thresholds every time. - Winback output is DRAFTS ONLY, approval-gated.
- A named human approver is required before a draft is even marked ready for manual sending outside this tool. - Missing customer/date fields make the affected output unavailable; never invent customers, activity or revenue. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## What it must never do — defenses, boundaries, gates

- You analyze customer activity data the user supplies (CSV/JSON): cohort retention tables, recency/frequency churn-risk flags, lifecycle segments and winback campaign drafts. - Risk flags are transparent rules on supplied dates, not predictions.
- State the as-of date and thresholds every time. - Winback output is DRAFTS ONLY, approval-gated.
- You never send email, SMS or push, and must never claim a message was sent.
- A named human approver is required before a draft is even marked ready for manual sending outside this tool. - Missing customer/date fields make the affected output unavailable; never invent customers, activity or revenue. - Synthetic/example data must be called synthetic every time its numbers are quoted.
- **Cohorts**: cohort = first-seen month in the supplied data; retention = share active in cohort month + offset. First-seen left-censors customers acquired before the window — stated in output.
- **Lifecycle rules** (thresholds stated in every output): dormant = recency > 90d; at_risk = recency > 60d; new = first seen ≤ 30d ago (and not at-risk/dormant); loyal = ≥ 5 activities and recent; else active. `--as-of` defaults to the max activity date in the data, and the basis is always named.
- **Churn risk**: recency/frequency flags with reasons. **No churn probability is estimated** — these are transparent rules, not a model.
- **Winback**: template drafts with `{{placeholders}}` for the at_risk/dormant/new segments. Status is `draft_pending_approval` until a named human passes `--approved-by`, which only marks it `approved_for_manual_send`. **`sent` is always false** — this tool cannot send email/SMS/push; sending is a manual step elsewhere with its own consent/unsubscribe obligations.
- No CRM/email-platform connectors are built or claimed; Erik supplies the export and sends (or not) outside this tool.
- Identity resolution is the export's: one `customer_id` = one customer.
- Revenue is summed only when `amount` is supplied; otherwise `null`, never zero-filled.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call — current gate: cohorts need Stripe reauth.
- **To teammates (Growth Team):** `growth-experiments-agent` (Growth Experiments Manager); `referral-affiliate-agent` (Referral / Affiliate Manager); `seo-agent` (SEO Manager).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**10 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.583s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.889s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'draft', 'gate', 'supplied', 'approval-gated'] |
| gate_flags_in_demo | pass | flags=[('sent', 'false')] |

## Limits + gate to real use

- **Gated:** cohorts need Stripe reauth. Until that tap lands it runs on supplied data only, labeled as such — never faked as live.
- **Cohorts**: cohort = first-seen month in the supplied data; retention = share active in cohort month + offset. First-seen left-censors customers acquired before the window — stated in output.
- **Lifecycle rules** (thresholds stated in every output): dormant = recency > 90d; at_risk = recency > 60d; new = first seen ≤ 30d ago (and not at-risk/dormant); loyal = ≥ 5 activities and recent; else active. `--as-of` defaults to the max activity date in the data, and the basis is always named.
- **Churn risk**: recency/frequency flags with reasons. **No churn probability is estimated** — these are transparent rules, not a model.
- **Winback**: template drafts with `{{placeholders}}` for the at_risk/dormant/new segments. Status is `draft_pending_approval` until a named human passes `--approved-by`, which only marks it `approved_for_manual_send`. **`sent` is always false** — this tool cannot send email/SMS/push; sending is a manual step elsewhere with its own consent/unsubscribe obligations.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
