# Procurement/Vendor Agent

Vendor register, contract/spend tracking with renewal alerts, weighted
quote comparison, purchase-request flow with a human approval gate, and
spend-by-category reporting — over data **you supply** as JSON. Python 3,
standard library only; no purchasing, payment, email or network.
**There is no auto-buy anywhere in this agent**: approving a request
records a named human's decision, nothing more. Missing data is marked
**unavailable**, never invented. Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies** his vendors,
contracts, quotes and requests. Nothing here connects to a bank, card,
marketplace or vendor portal, or claims to; bundled example data is
labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/procurement-vendor-agent
python3 -m procurement demo                                # labeled synthetic sample
python3 -m procurement add-vendor --store proc.json --name "Acme Cloud" --category hosting
python3 -m procurement list-vendors --store proc.json
python3 -m procurement add-contract --store proc.json --vendor "Acme Cloud" \
    --annual-spend 12000 --category hosting --renewal-date 2027-02-01 --terms "annual, auto-renew"
python3 -m procurement renewals --store proc.json --within-days 90 [--as-of 2026-12-24]
python3 -m procurement spend --store proc.json             # by category
python3 -m procurement compare-quotes quotes.json          # weighted price/terms/support
python3 -m procurement add-request --store proc.json --id PR-1 --item "10 laptops" --estimated-cost 9000
python3 -m procurement submit-request  --store proc.json --id PR-1
python3 -m procurement approve-request --store proc.json --id PR-1 --approver Erik
python3 -m procurement reject-request  --store proc.json --id PR-1 --approver Erik
python3 -m procurement list-requests --store proc.json
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error with a
clean `error: ...` on stderr.

## What it computes (and limits)

- **Vendor register** (`vendors.py`): name (unique), category, contact,
  status; unsupplied fields read `unavailable`.
- **Contracts/spend**: vendor, category, annual spend, renewal date,
  terms. Renewal alerts list contracts renewing within N days of a
  stated as-of date (default today), overdue flagged, sorted soonest
  first; contracts with no renewal date are listed as unavailable, not
  silently dropped. Spend-by-category sums **supplied** annual spend
  with share %; actual invoiced spend is unavailable unless supplied.
- **Quote comparison** (`quotes.py`): weighted score over price
  (inverse-normalized, cheapest = 100), terms and support (supplied
  1..5 -> 0..100). Default weights price 0.5 / terms 0.25 / support
  0.25, overridable in the quotes file (`weights`, must sum to 1).
  A missing factor is named and weights renormalize over supplied
  factors, stated in the output. The score ranks supplied quotes; it
  does not verify them and is not a buy decision.
- **Purchase requests** (`requests.py`): strict state machine
  draft -> pending -> approved/rejected. Draft cannot skip pending,
  approved/rejected are terminal, and approve/reject **require a named
  human approver**. Every decision carries: "decision recorded only -
  no purchase, payment or order was placed."

## LangChain tools

`procurement/langchain_tools.py`: `spend_report`, `renewals`,
`compare_quote_file` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids buying/auto-approval
and requires unavailable-not-invented plus synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m procurement demo` on `examples/` — **generated sample data,
invented vendors, not Erik's or any real company's records** (see
`examples/README.md`). Rerun 2026-12-24:

- Spend: total **18,000/yr** — hosting 12,000 (66.67%), software 3,600
  (20%), office 2,400 (13.33%)
- Renewals within 90 days of 2026-12-24: Acme Cloud renews 2027-02-01
  (**39 days**); Gamma Supplies unavailable (no renewal date supplied);
  Beta SaaS (2027-08-15) outside the window
- Quotes (weights 0.5/0.25/0.25): Delta Host **75.0** (cheapest at
  9,000), Acme Cloud **68.75** (11,000, best support), Epsilon Cloud
  **43.75** (13,000) — ranking only, no order placed
- Requests: PR-1 pending (awaiting a named human), PR-2 draft

## Testing

12 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
vendor duplicates, renewal window/overdue/unavailable-date, spend shares,
bad contract rejection, weighted quote math + missing-factor
renormalization + bad weights, request happy path with named approver,
illegal transitions (skip-pending, terminal, approver-less), full CLI
flow + exit codes, demo on synthetic examples, LangChain tools plain.

## Honest limits / gates

- **Real data gate:** Erik supplies vendors/contracts/quotes. No bank,
  card, marketplace, vendor-portal or email connectors are built or
  claimed; adding one is a separate, explicitly-approved step.
- **No auto-buy, ever, in this agent** — a human still places any order
  outside it, with their own payment method and confirmation.
- Quote terms/support scores are human judgments supplied as 1..5; the
  math cannot detect a bad quote, hidden fees, or a scam vendor.
- Single JSON store file, in-memory: right-sized for a small vendor
  list, not an ERP.

## License

MIT — see LICENSE.
