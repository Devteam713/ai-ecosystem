# Referral / Affiliate Agent — AGENT.md

**Agent:** `referral-affiliate-agent`  
**Role:** Referral / Affiliate Manager  
**Department:** Revenue Department (CRO org)  
**Team:** Growth Team  
**Data source:** supplied — program records supplied; payout gated  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Program/referral register, commission calculation, approval-gated payout batches, fraud heuristic flags (Growth Team).**

Program tracker, referral/affiliate register, commission calculation, approval-gated payout batches and fraud heuristic flags — over data **you supply** as CSV/JSON. Python 3.12, standard library only; no connectors, no network, **no payment integration**. Missing data is **unavailable**, never invented; identity fields are always masked. Original code, no vendor branding. The gate to real numbers is explicit: **Erik supplies the referral export / program config**. Bundled examples are labeled synthetic everywhere.

Specific duties:
- Program/referral register
- Commission calculation
- Approval-gated payout batches
- Fraud heuristic flags (Growth Team)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m referralagent demo
python3 -m referralagent commissions referrals.csv --rate 0.10
```

LangChain tools: `commission_report`, `fraud_flags`, `payout_batch`, `program_tracker`, `referral_register`.

- Program tracker, referral/affiliate register, commission calculation, approval-gated payout batches and fraud heuristic flags — over data **you supply** as CSV/JSON.
- The gate to real numbers is explicit: **Erik supplies the referral export / program config**.
- Exit **0** ok, **2** input error (error: ... on stderr).
- Program config JSON: name, status, commission_rate, flat_commission, cookie_days, min_payout, start_date, currency, terms_url, notes (single object or {"programs": [...]}). - **Commissions**: eligible statuses only (approved, completed, confirmed, paid_eligible); pending/refunded/cancelled/rejected/fraud earn 0 with the reason; unknown statuses are unavailable, never assumed eligible.
- Identities render as al***#<sha256-prefix>; raw email/device values are never echoed. referralagent/langchain_tools.py: program_tracker, referral_register, commission_report, payout_batch, fraud_flags — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.

## How it thinks (decision rules)

- Program tracker, referral/affiliate register, commission calculation, approval-gated payout batches and fraud heuristic flags — over data **you supply** as CSV/JSON.
- Missing data is **unavailable**, never invented; identity fields are always masked.
- The gate to real numbers is explicit: **Erik supplies the referral export / program config**.
- Exit **0** ok, **2** input error (error: ... on stderr).
- Program config JSON: name, status, commission_rate, flat_commission, cookie_days, min_payout, start_date, currency, terms_url, notes (single object or {"programs": [...]}). - **Commissions**: eligible statuses only (approved, completed, confirmed, paid_eligible); pending/refunded/cancelled/rejected/fraud earn 0 with the reason; unknown statuses are unavailable, never assumed eligible.
- SYSTEM_PROMPT.md carries the payout gate. python3 -m referralagent demo on the synthetic examples (**synthetic sample data**, rerun 2026-12-24): 12 fake referrals, 5 partners.
- Commissions at 10%: partner-a 15.00, partner-b 26.00, partner-c 9.00, partner-e 16.00, total **66.00** (pending/refunded excluded, missing amount unavailable).

## What it must never do — defenses, boundaries, gates

- You track referral and affiliate programs over data the user supplies (CSV/JSON): partner register, commission calculation, payout batches and fraud flags. - Payouts are approval-gated and NEVER sent by this tool.
- Without a named human approver a batch stays pending_approval; even approved, payment happens manually outside this tool.
- Never claim money was paid. - Commissions are computed only from supplied amounts/rates and eligible statuses; missing amounts are unavailable, never invented. - Fraud flags are heuristics for human review, not proof of fraud.
- **Commissions**: eligible statuses only (`approved, completed, confirmed, paid_eligible`); `pending/refunded/cancelled/rejected/fraud` earn 0 with the reason; unknown statuses are unavailable, never assumed eligible. Rate = per-row `commission_rate`, else `--rate`, else `--flat` amount. Missing amount/rate → unavailable.
- **Payout gate**: batch is `pending_approval` until a named human passes `--approved-by`, which only marks it `approved_for_manual_payout`. **`paid` is always false** — payment is a manual step outside this tool. `--min-payout` holds small lines.
- **Fraud flags** (heuristics for human review, not proof): self-referral (referrer == referee), velocity (> N referrals/partner/day, default 10), duplicate referee across partners, shared masked email/device across referees. Identities render as `al***#<sha256-prefix>`; raw email/device values are never echoed.
- No affiliate-network, payment-processor or CRM connectors are built or claimed; Erik supplies exports and pays (or not) outside this tool.
- Attribution/cookie logic lives in the source system; this computes on the rows as supplied.
- Tax forms, clawback policy and partner terms are out of scope.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Growth Team):** `growth-experiments-agent` (Growth Experiments Manager); `retention-lifecycle-agent` (Retention / Lifecycle Manager); `seo-agent` (SEO Manager).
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
| normal_demo | pass | exit=0 0.627s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.86s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'gate', 'supplied', 'approval-gated'] |

## Limits + gate to real use

- **Supplied-data only:** program records supplied; payout gated. Real use = Erik supplies the exports/records named in the README.
- **Commissions**: eligible statuses only (`approved, completed, confirmed, paid_eligible`); `pending/refunded/cancelled/rejected/fraud` earn 0 with the reason; unknown statuses are unavailable, never assumed eligible. Rate = per-row `commission_rate`, else `--rate`, else `--flat` amount. Missing amount/rate → unavailable.
- **Payout gate**: batch is `pending_approval` until a named human passes `--approved-by`, which only marks it `approved_for_manual_payout`. **`paid` is always false** — payment is a manual step outside this tool. `--min-payout` holds small lines.
- **Fraud flags** (heuristics for human review, not proof): self-referral (referrer == referee), velocity (> N referrals/partner/day, default 10), duplicate referee across partners, shared masked email/device across referees. Identities render as `al***#<sha256-prefix>`; raw email/device values are never echoed.
- No affiliate-network, payment-processor or CRM connectors are built or claimed; Erik supplies exports and pays (or not) outside this tool.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
