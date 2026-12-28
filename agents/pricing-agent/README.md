# Pricing Agent

Pricing models (tiers, usage, bundles), elasticity scenarios labeled as
**model estimates with explicit assumptions**, a competitor price
register from supplied data, a discount approval gate, and a price
change log over a JSON store **you own**. Python 3.12, standard library
only; no database, no connectors, no network, no scraping. Original
code, no vendor branding.

**Discounts apply only after a named human approver approves**, and this
tool never changes billing (`discount_applied_by_agent` always `false`).
Elasticity is supplied by you, never defaulted. The bundled example is
labeled synthetic everywhere it appears; missing values are
**unavailable** with a reason, never invented.

## Quick start

```bash
cd ~/workspace/pricing-agent
python3 -m pricing demo                                      # labeled synthetic sample
python3 -m pricing analyze examples/synthetic_pricing.json   # validate + summarize a supplied pricing file (read-only)
python3 -m pricing add plan --name Pro --price 79
python3 -m pricing add plan --name "Usage add-on" --model usage --price 10 \
    --included-units 1000 --overage-per-unit 0.02
python3 -m pricing add plan --name "Starter + Usage" --model bundle \
    --component PLAN-1 --component PLAN-3 --bundle-discount-pct 10
python3 -m pricing quote PLAN-3 --units 1500                 # usage quote
python3 -m pricing scenario --current-price 79 --proposed-price 89 \
    --current-units 200 --elasticity -0.8 \
    --assumption "elasticity from 2026 price test"           # model estimate
python3 -m pricing add competitor --competitor "Rival A" --name Basic \
    --price 25 --source "their pricing page, checked by hand" --as-of 2026-12-01
python3 -m pricing add discount --plan-id PLAN-2 --pct 20 --reason "annual prepay"
python3 -m pricing approve-discount DISC-1 --approver "Erik"
python3 -m pricing add price-change --plan-id PLAN-1 --new-price 35 \
    --approver "Erik" --effective-date 2027-01-01
python3 -m pricing list [--own-plan PLAN-2]
python3 -m pricing report [--own-plan PLAN-2] [--format json] [--out report.md]
python3 -m unittest discover -s tests -v                     # 16 tests
# All store commands accept --store path/to/store.json
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable values are reported in-band), **2** usage/input error
with a clean `error: ...` on stderr.

## Architecture

```
pricing-store.json ─▶ core.py   store load/save + validation, quotes,
                                elasticity, competitors, discounts, log
                      report.py report assembly + Markdown rendering
cli.py                argparse: demo/analyze/add/list/quote/scenario/
                      approve-discount/report
langchain_tools.py    5 tools over the same modules (plain functions if
                      langchain_core is absent) + SYSTEM_PROMPT
```

## Model and definitions (and their limits)

- **Plans**: model `tier` (flat monthly price), `usage` (base price +
  included units + overage per unit beyond them), or `bundle` (component
  plan prices summed, less a stated bundle discount %). A quote missing
  a needed price/rate/units is unavailable with the gap named — e.g. a
  usage quote without `--units`, or overage usage with no recorded rate.
- **Elasticity scenario**: constant-elasticity model estimate,
  `%units = elasticity × %price`, with revenue before/after. Requires at
  least one explicit `--assumption`; output is labeled
  `MODEL ESTIMATE — not a forecast` and echoes the assumptions plus a
  caveat (churn, mix, competition, seasonality not modeled). Missing
  elasticity/units → unavailable; elasticity is never defaulted.
- **Competitor register**: supplied records only (competitor, plan,
  price, period, source, as-of). Nothing is scraped or fetched. Vs-own
  comparison is `(competitor − own) / own × 100` when both prices exist;
  a missing price makes the comparison unavailable, and stale as-of
  dates are shown, not hidden.
- **Discount approval gate**: discounts start `pending` with no
  effective price. Approval/rejection requires a named approver; only
  then is an effective price computed. Applying it in billing is a
  human step outside this tool.
- **Price change log**: recording a change requires a named approver,
  logs old → new with % change and effective date, and updates the
  local store price. Billing systems are changed elsewhere, by a human.

## LangChain tools

`pricing/langchain_tools.py`: `pricing_report(store_path, own_plan_id)`,
`plan_quote(store_path, plan_id, units)`,
`elasticity_estimate(current_price, proposed_price, current_units,
elasticity, assumption)`, `competitor_prices(store_path, own_plan_id)` —
JSON strings, wrapped with `@tool` when `langchain_core` is importable,
plain functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`)
requires quoting assumptions with any elasticity number and calling
synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m pricing demo` runs on `examples/synthetic_pricing.json` —
**generated sample data, not Erik's or any real product's pricing** (see
`examples/README.md`). Rerun 2026-12-24:

- Quotes: Starter **29**, Pro **79**, Usage at 1500 units **20**
  (10 + 500 × 0.02), Starter+Usage bundle **35.10** ((29+10) × 0.9)
- Competitors vs Pro: Rival A 25 (**−68.35%**), Rival B 99 (**+25.32%**),
  Rival C price missing → comparison unavailable
- Discounts: DISC-1 approved 20% → effective **63.20**; DISC-2 pending
  50% → no effective price (approval gate)
- Price log: Starter 25 → 29 (+16.0%), approver recorded
- Elasticity scenario (synthetic −0.8): 79 → 89 (+12.66%) → estimated
  units **179.75**, estimated revenue **15,997.47** vs 15,800 before —
  labeled model estimate with assumptions, not a forecast

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
tier/usage/bundle quote math, missing-input unavailability, elasticity
math/label/assumption requirement, competitor vs-own math, discount
approval gate, price-change approver + log, validation, CLI demo
numbers, add/quote/scenario roundtrip, exit codes, Markdown report,
LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik maintains the store, including competitor
  prices and their sources. No billing/Stripe or scraping connectors
  are built or claimed; adding one is a separate, explicitly-approved
  step with its own credentials.
- The elasticity model is one equation under stated assumptions. It
  does not know your churn, segments, or competitors' reactions, and
  must not be quoted as a forecast.
- Prices are monthly amounts in one store currency; taxes, proration,
  annual/monthly conversion, and seat math beyond included units are
  not modeled.
- Single JSON file, last-writer-wins. Keep it in git if history matters.

## License

MIT — see LICENSE.
