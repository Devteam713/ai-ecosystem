# Partnerships / BD Agent

Partner register, BD deal pipeline (weighted by supplied or stated-default stage probabilities), referral/commission tracking, co-marketing tasks, agreement renewal alerts, and partner scorecards — all from **supplied** records. Python 3.12, standard library only; no network, no connectors,
no secrets (secret-shaped fields are refused by validation). Missing data
is reported as **unavailable**, never invented. Bundled examples are
labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/partnerships-bd-agent
python3 -m partnerships demo
python3 -m partnerships partners examples/synthetic_partners.json --as-of 2026-01-01
python3 -m partnerships pipeline examples/synthetic_partners.json --as-of 2026-01-01
python3 -m partnerships referrals examples/synthetic_partners.json --as-of 2026-01-01
python3 -m partnerships comarketing examples/synthetic_partners.json --as-of 2026-01-01
python3 -m partnerships renewals examples/synthetic_partners.json --as-of 2026-01-01
python3 -m partnerships scorecard examples/synthetic_partners.json --as-of 2026-01-01
python3 -m unittest discover -s tests -v
```

JSON on stdout; exit **0** ok, **2** error. `demo` runs on the synthetic
example at fixed as-of 2026-01-01.

## Demo (real run; synthetic data)

`python3 -m partnerships demo` — **4 invented partners** (reseller/technology/
community/referral), 4 deals: weighted pipeline **$32,300** (closed_won
$20,000 + proposal $15,000×0.5 + negotiation $8,000×0.6 supplied probability;
1 qualified deal missing value, excluded and counted). Referrals: 4,
commission due **$2,000**, paid $500, outstanding **$1,500**; 1 closed
referral missing value/rate → commission unavailable, not estimated.
Co-marketing: 1 overdue, 1 upcoming, 1 undated (external tasks gated).
Agreement alerts ≤90d: Old Alliance expired (−31d), Northwind expiring
(59d, auto_renew false); Local Chamber named missing an end date.
Scorecards: Northwind 62.5 developing, Acme 17.5 weak, Local Chamber 0.0
(only signal: 1 open co-marketing task), Old Alliance insufficient_data.

## LangChain tools

`partnerships/langchain_tools.py` — JSON-string tools, `@tool` when
`langchain_core` is importable, plain functions otherwise. `SYSTEM_PROMPT`
(see SYSTEM_PROMPT.md) carries the approval gates.

## Honest limits / gates

- Weighted pipeline and scorecards are arithmetic over supplied records, not forecasts. Missing values/rates/dates are unavailable and excluded, never estimated.
- No CRM, e-signature, or payment connectors. Signing/renewing agreements, promising commission terms, publishing co-marketing, contacting partners, or paying commissions each require Erik's explicit approval naming partner and amount/action.
- Single JSON file in, JSON out; no locking/multi-writer store.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
