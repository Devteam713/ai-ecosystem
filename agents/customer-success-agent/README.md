# Customer Success Agent

Post-sale account health over **supplied** usage/support/renewal signals: transparent weighted health score, onboarding milestones, renewal risk, QBR brief drafts, playbook tasks. Distinct from customer-support (ticket handling) and sales-crm (prospecting/closing). Python 3.12, standard library only; no network, no connectors,
no secrets (secret-shaped fields are refused by validation). Missing data
is reported as **unavailable**, never invented. Bundled examples are
labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/customer-success-agent
python3 -m customersuccess demo
python3 -m customersuccess summary examples/synthetic_accounts.json --as-of 2026-01-01
python3 -m customersuccess health examples/synthetic_accounts.json --as-of 2026-01-01
python3 -m customersuccess onboarding examples/synthetic_accounts.json --as-of 2026-01-01
python3 -m customersuccess renewals examples/synthetic_accounts.json --as-of 2026-01-01
python3 -m customersuccess playbook examples/synthetic_accounts.json --as-of 2026-01-01
python3 -m customersuccess qbr examples/synthetic_accounts.json --as-of 2026-01-01
python3 -m unittest discover -s tests -v
```

JSON on stdout; exit **0** ok, **2** error. `demo` runs on the synthetic
example at fixed as-of 2026-01-01.

## Demo (real run; synthetic data)

`python3 -m customersuccess demo` — **4 invented accounts**, as-of 2026-01-01:
Alpha **92.3 healthy**, Beta **37.2 at_risk**, Gamma **65.1 watch** (seat/support
unavailable, weights renormalized), Delta **insufficient_data** (no signals,
score null — not zero). Bands 1/1/1/1; known ARR $42,000 with 1 account
missing ARR. Renewals ≤90d: Beta critical (45d), Gamma high (78d), Delta
named missing a renewal date. Onboarding: Alpha 66.7% in progress, Beta 50%
blocked_overdue, Gamma/Delta unavailable. Playbook: **6 tasks** (save play,
onboarding unblock, 2 renewal plans, enablement, data gap); customer-facing
ones carry `approval_required`. QBR example is draft-only with gate text.

## LangChain tools

`customersuccess/langchain_tools.py` — JSON-string tools, `@tool` when
`langchain_core` is importable, plain functions otherwise. `SYSTEM_PROMPT`
(see SYSTEM_PROMPT.md) carries the approval gates.

## Honest limits / gates

- Health is arithmetic over supplied signals with stated weights — not a churn prediction and not ML. Missing signals renormalize and are named unavailable; an account with no signals is `insufficient_data`, never scored zero.
- No CRM/product-analytics/support-desk connectors: signals are whatever JSON you supply, as fresh as your export.
- QBR briefs and customer-facing playbook tasks are drafts. Sending anything to a customer, offering discounts/credits, or committing dates requires Erik's explicit approval naming recipient and action.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
