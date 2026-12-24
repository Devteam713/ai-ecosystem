# Real Estate Agent

Mortgage amortisation, rent-vs-buy, rental returns (NOI / cap rate /
cash-on-cash), down-payment savings planning and weighted property
scoring over **figures you supply**. Python 3.12, standard library only;
no network, no listings feed, no connectors. Planning/tracking only —
arithmetic on stated assumptions, **not financial advice** and not a
prediction. Missing inputs return `unavailable` with a reason, never
invented. Bundled examples are labeled synthetic everywhere.

Useful for a generic house goal: set a down-payment target (down payment
plus closing costs), get the monthly savings needed or the projected
date, then compare rent-vs-buy on your own assumptions.

## Quick start

```bash
cd ~/workspace/real-estate-agent
python3 -m realestate demo
python3 -m realestate mortgage --principal 240000 --rate 6.5 --years 30 [--extra 200]
python3 -m realestate rent-vs-buy --price 300000 --down 60000 --rate 6.5 \
  --horizon-years 7 --rent 1800 --rent-growth 3 --appreciation 3 \
  --property-tax 1.1 --insurance-annual 1800 --maintenance 1 \
  --closing-cost 2 --selling-cost 6
python3 -m realestate investment --price 200000 --rent 1500 --vacancy 5 \
  --expenses 6000 --down 40000 --rate 6.5 --years 30
python3 -m realestate savings --target 60000 --saved 10000 --monthly 1000
python3 -m realestate savings --target 60000 --saved 10000 --months 36
python3 -m realestate score examples/synthetic_properties.json
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok (unavailable reported in-band), **2**
usage/input error with `error: ...` on stderr.

## What it computes

- **Mortgage**: monthly payment, full amortisation schedule
  (principal/interest split per month, yearly summary), total interest,
  payoff months; `--extra` models extra principal. Fixed rate only;
  payment excludes taxes/insurance/fees (stated in output).
- **Rent vs buy**: total rent over the horizon (with your rent-growth
  assumption) vs buy net cost = down + closing + mortgage paid +
  carrying costs − net sale proceeds. All assumptions echoed; carrying
  costs held flat on purchase price; no tax-benefit, opportunity-cost
  or PMI modelling — that limit is printed in the output.
- **Investment**: gross/effective rent, NOI, cap rate; annual cash flow
  and cash-on-cash only when down payment + rate + term are supplied,
  otherwise unavailable with reason.
- **Savings**: monthly needed for a month count, or months + projected
  date for a monthly contribution; optional return assumption compounds
  monthly and is echoed.
- **Scoring**: your 0-10 criterion scores × your weights. Missing
  criteria are excluded with weights renormalised and coverage % shown —
  never filled in.

## Demo (real run on labeled synthetic/generic figures)

`python3 -m realestate demo` — **generic example figures, not a real
listing**. Rerun 2026-12-24: $240k at 6.5%/30y → payment **1,516.96/mo**,
total interest **306,106.77**; rent-vs-buy example (7y horizon) rent
**165,509.18** vs buy net **120,299.20** on the stated assumptions;
investment example NOI **11,100**, cap **5.55%**, cash-on-cash **7.75%**
(0% loan assumption in demo); $60k down-payment target, $10k saved,
$1k/mo → **50 months**, projected 2030-03-01; synthetic property scores
B 7.25 (80% coverage) > A 6.8 > C 6.6.

## LangChain tools

`realestate/langchain_tools.py`: `mortgage_summary`,
`rent_vs_buy_summary`, `rental_returns`, `down_payment_plan` — JSON
strings, `@tool`-wrapped when `langchain_core` is importable, plain
functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) bans
invented listings/rates and requires approval before any outreach,
viewing, offer or application.

## Honest limits / gates

- No listings, valuations, rate quotes or market data — Erik supplies
  every figure. No agent/seller contact, viewings, offers or loan
  applications are made by this tool; those need his explicit approval
  naming the exact action.
- Fixed-rate amortisation only (no ARM/interest-only/balloon).
- Rent-vs-buy is only as good as its assumptions; small changes in
  appreciation/horizon flip the answer, which is why assumptions print.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
