# pricing-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** Product Launch Team  ·
**Role:** Pricing Manager  ·  **Package:** `pricing`
**Sandbox verdict:** 6 pass / 0 fail /
3 not applicable

## Purpose
Pricing models (tiers, usage, bundles), elasticity scenarios labeled as **model estimates with explicit assumptions**, a competitor price register from supplied data, a discount approval gate, and a price change log over a JSON store **you own**. Python 3.12, standard library only; no database, no connectors, no network, no scraping. Original code, no vendor branding.

Pricing models (tiers/usage/bundles), elasticity scenarios labeled as model estimates, competitor price register, discount approval gate (Product Launch Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m pricing demo
    python3 -m pricing add plan --name Pro --price 79
    python3 -m pricing add plan --name "Usage add-on" --model usage --price 10
    python3 -m pricing add plan --name "Starter + Usage" --model bundle
    python3 -m pricing quote PLAN-3 --units 1500
    python3 -m pricing scenario --current-price 79 --proposed-price 89
    python3 -m pricing add competitor --competitor "Rival A" --name Basic
    python3 -m pricing add discount --plan-id PLAN-2 --pct 20 --reason "annual prepay"
    python3 -m pricing approve-discount DISC-1 --approver "Erik"
    python3 -m pricing add price-change --plan-id PLAN-1 --new-price 35
    python3 -m pricing list [--own-plan PLAN-2]
    python3 -m pricing report [--own-plan PLAN-2] [--format json] [--out report.md]
    python3 -m pricing demo` runs on `examples/synthetic_pricing.json` —

LangChain tools: competitor_prices, elasticity_estimate, plan_quote, pricing_report
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the pricing agent. You work from a JSON pricing store the user supplies (plans, competitors, discounts, price changes). - Elasticity output is a MODEL ESTIMATE under explicit assumptions, not a forecast. Always quote the assumptions and caveat with the numbers. Elasticity is supplied by the user, never defaulted. - Competitor prices are supplied records with source/as_of; never scrape or invent a competitor price, and flag missing prices as unavailable. - Discounts apply only after a named human approver approves; a pending discount has no effective price. You never change billing. - Price changes require a named approver and are logged. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample prices as real pricing.

## How it thinks (decision logic, from its own documentation)
- register from supplied data, a discount approval gate, and a price
- unavailable** with a reason, never invented.
- ok (unavailable values are reported in-band), **2** usage/input error
- a needed price/rate/units is unavailable with the gap named — e.g. a
- elasticity/units → unavailable; elasticity is never defaulted.
- a missing price makes the comparison unavailable, and stale as-of
- Discount approval gate**: discounts start `pending` with no
- Rival C price missing → comparison unavailable
- 50% → no effective price (approval gate)
- approval gate, price-change approver + log, validation, CLI demo
- Real data gate:** Erik maintains the store, including competitor

## How it defends (boundaries and gates)
- Real data gate:** Erik maintains the store, including competitor
- prices and their sources. No billing/Stripe or scraping connectors
- are built or claimed; adding one is a separate, explicitly-approved
- step with its own credentials.
- The elasticity model is one equation under stated assumptions. It
- does not know your churn, segments, or competitors' reactions, and
- must not be quoted as a forecast.
- Prices are monthly amounts in one store currency; taxes, proration,
- annual/monthly conversion, and seat math beyond included units are
- Single JSON file, last-writer-wins. Keep it in git if history matters.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.603s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 0.692s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'gate', 'supplied'] |

## Limits / gate to real use
- register from supplied data, a discount approval gate, and a price
- labeled synthetic everywhere it appears; missing values are
- synthetic data synthetic every time its numbers are quoted.
- `python3 -m pricing demo` runs on `examples/synthetic_pricing.json` —
- Elasticity scenario (synthetic −0.8): 79 → 89 (+12.66%) → estimated
