# Insurance Agent

Policy register, premium totals, renewal alerts, coverage-gap checklist
and claim tracking over **policies/claims you supply** as JSON. Python
3.12, standard library only; no network, no insurer connectors.
**Tracking only — not insurance advice**, no buy/cancel recommendations.
Missing premiums/dates are excluded and named with coverage counts
("total covers 3 of 4 policies"), never estimated. Bundled examples are
labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/insurance-agent
python3 -m insurance demo
python3 -m insurance register examples/synthetic_policies.json
python3 -m insurance renewals policies.json --within-days 90 [--as-of 2026-01-01]
python3 -m insurance gaps policies.json --checklist auto,home,life,health
python3 -m insurance claims policies.json [--as-of 2026-01-31]
python3 -m unittest discover -s tests -v
```

Input JSON: `{"policies":[...], "claims":[...]}` (or a bare list).
Policy fields: `type, provider, premium, premium_frequency`
(monthly|quarterly|annual), `renewal_date, coverage_limit, deductible`.
Claim fields: `id, type, status, amount_claimed, amount_paid,
opened_date, closed_date`. JSON on stdout; exit **0** ok, **2** error.

## What it computes

- **Register**: per-policy annualised premium (monthly ×12, quarterly
  ×4), annual total with coverage count, missing-premium types named.
- **Renewals**: days-until from `--as-of` (default today), overdue
  flagged, sorted; policies without a renewal date named separately.
- **Gaps**: your checklist categories present/missing in the register,
  plus register types not on your checklist and duplicate types. A
  match report only — not a judgement on needed/adequate coverage.
- **Claims**: counts by status, totals claimed/paid with coverage
  counts, paid % of claimed, days open (to close date or `--as-of`).

## Demo (real run on labeled synthetic data)

`python3 -m insurance demo` — **invented policies/claims**. Rerun
2026-12-24: annual premium total **3,600** covering **3 of 4** policies
(umbrella premium missing, named); renewals from 2026-01-01: auto 30d,
health 31d, home 73d; checklist gap: **life** missing; claims 1 open /
1 closed, claimed **1,500**, paid **1,300** (86.7%).

## LangChain tools

`insurance/langchain_tools.py`: `policy_register`, `upcoming_renewals`,
`coverage_check`, `claims_status` — JSON strings, `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` requires Erik's explicit approval before contacting an
insurer, filing a claim, or buying/renewing/cancelling anything.

## Honest limits / gates

- No insurer/broker integration, quotes, claim filing or policy changes
  — separate, explicitly-approved steps only.
- Coverage limits/deductibles are stored and shown, not evaluated;
  adequacy is a licensed-professional question, not this tool's.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
