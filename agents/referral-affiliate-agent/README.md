# Referral / Affiliate Agent

Program tracker, referral/affiliate register, commission calculation,
approval-gated payout batches and fraud heuristic flags — over data
**you supply** as CSV/JSON. Python 3.12, standard library only; no
connectors, no network, **no payment integration**. Missing data is
**unavailable**, never invented; identity fields are always masked.
Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies the referral
export / program config**. Bundled examples are labeled synthetic
everywhere.

## Quick start

```bash
cd ~/workspace/referral-affiliate-agent
python3 -m referralagent demo
python3 -m referralagent program     program.json
python3 -m referralagent register    referrals.csv
python3 -m referralagent commissions referrals.csv --rate 0.10
python3 -m referralagent payouts     referrals.csv --rate 0.10 [--min-payout 25]
python3 -m referralagent payouts     referrals.csv --rate 0.10 --approved-by "Erik"
python3 -m referralagent fraud       referrals.csv [--velocity-per-day 10]
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## Input schema

Referral rows: `referral_id, referrer_id` (or `affiliate_id/partner_id`),
`referee_id, date, order_amount, status`, optional per-row
`commission_rate`, optional `referee_email` / `device_id` (used only for
masked duplicate detection). Program config JSON: `name, status,
commission_rate, flat_commission, cookie_days, min_payout, start_date,
currency, terms_url, notes` (single object or `{"programs": [...]}`).

## Methods, gates and limits

- **Commissions**: eligible statuses only (`approved, completed,
  confirmed, paid_eligible`); `pending/refunded/cancelled/rejected/fraud`
  earn 0 with the reason; unknown statuses are unavailable, never
  assumed eligible. Rate = per-row `commission_rate`, else `--rate`,
  else `--flat` amount. Missing amount/rate → unavailable.
- **Payout gate**: batch is `pending_approval` until a named human
  passes `--approved-by`, which only marks it
  `approved_for_manual_payout`. **`paid` is always false** — payment is
  a manual step outside this tool. `--min-payout` holds small lines.
- **Fraud flags** (heuristics for human review, not proof): self-referral
  (referrer == referee), velocity (> N referrals/partner/day, default
  10), duplicate referee across partners, shared masked email/device
  across referees. Identities render as `al***#<sha256-prefix>`; raw
  email/device values are never echoed.

## LangChain tools

`referralagent/langchain_tools.py`: `program_tracker`,
`referral_register`, `commission_report`, `payout_batch`, `fraud_flags`
— JSON strings, `@tool`-wrapped when `langchain_core` is importable,
plain functions otherwise. `SYSTEM_PROMPT.md` carries the payout gate.

## Demo (synthetic)

`python3 -m referralagent demo` on the synthetic examples (**synthetic
sample data**, rerun 2026-12-24): 12 fake referrals, 5 partners.
Commissions at 10%: partner-a 15.00, partner-b 26.00, partner-c 9.00,
partner-e 16.00, total **66.00** (pending/refunded excluded, missing
amount unavailable). Payout batch: `pending_approval`, payable 66.00,
`paid: false`. Fraud flags (demo velocity threshold 3/day):
self_referral partner-b, velocity partner-e (4 in a day),
duplicate_referee cust-1, shared_device (masked). Program tracker lists
missing fields flat_commission/terms_url/notes. 11 tests, all passing.

## Honest limits / gates

- No affiliate-network, payment-processor or CRM connectors are built
  or claimed; Erik supplies exports and pays (or not) outside this tool.
- Attribution/cookie logic lives in the source system; this computes on
  the rows as supplied.
- Tax forms, clawback policy and partner terms are out of scope.

## License

MIT — see LICENSE.
