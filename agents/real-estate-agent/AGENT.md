# Real Estate Agent — AGENT.md

**Agent:** `real-estate-agent`  
**Role:** Real Estate Analyst  
**Department:** Finance Department (CFO org)  
**Team:** — (department staff, no named team)  
**Data source:** supplied — no MLS/listing connector authorized  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Mortgage amortisation, rent-vs-buy, cap rate/cash-on-cash/NOI, down-payment plan.**

Mortgage amortisation, rent-vs-buy, rental returns (NOI / cap rate / cash-on-cash), down-payment savings planning and weighted property scoring over **figures you supply**. Python 3.12, standard library only; no network, no listings feed, no connectors. Planning/tracking only — arithmetic on stated assumptions, **not financial advice** and not a prediction. Missing inputs return `unavailable` with a reason, never invented. Bundled examples are labeled synthetic everywhere. Useful for a generic house goal: set a down-payment target (down payment plus closing costs), get the monthly savings needed or the projected date, then compare rent-vs-buy on your own assumptions.

Specific duties:
- Mortgage amortisation
- Rent-vs-buy
- Cap rate/cash-on-cash/NOI
- Down-payment plan

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m realestate demo
python3 -m realestate mortgage --principal 240000 --rate 6.5 --years 30 [--extra 200]
python3 -m realestate rent-vs-buy --price 300000 --down 60000 --rate 6.5
python3 -m realestate investment --price 200000 --rent 1500 --vacancy 5
python3 -m realestate savings --target 60000 --saved 10000 --monthly 1000
python3 -m realestate savings --target 60000 --saved 10000 --months 36
python3 -m realestate score examples/synthetic_properties.json
```

LangChain tools: `down_payment_plan`, `mortgage_summary`, `rent_vs_buy_summary`, `rental_returns`.

- Exit **0** ok (unavailable reported in-band), **2** usage/input error with error: ... on stderr. - **Mortgage**: monthly payment, full amortisation schedule (principal/interest split per month, yearly summary), total interest, payoff months; --extra models extra principal.
- Fixed rate only; payment excludes taxes/insurance/fees (stated in output). - **Rent vs buy**: total rent over the horizon (with your rent-growth assumption) vs buy net cost = down + closing + mortgage paid + carrying costs − net sale proceeds.
- All assumptions echoed; carrying costs held flat on purchase price; no tax-benefit, opportunity-cost or PMI modelling — that limit is printed in the output. - **Investment**: gross/effective rent, NOI, cap rate; annual cash flow and cash-on-cash only when down payment + rate + term are supplied, otherwise unavailable with reason. - **Savings**: monthly needed for a month count, or months + projected date for a monthly contribution; optional return assumption compounds monthly and is echoed. - **Scoring**: your 0-10 criterion scores × your weights.
- Rerun 2026-12-24: $240k at 6.5%/30y → payment **1,516.96/mo**, total interest **306,106.77**; rent-vs-buy example (7y horizon) rent **165,509.18** vs buy net **120,299.20** on the stated assumptions; investment example NOI **11,100**, cap **5.55%**, cash-on-cash **7.75%** (0% loan assumption in demo); $60k down-payment target, $10k saved, $1k/mo → **50 months**, projected 2030-03-01; synthetic property scores B 7.25 (80% coverage) > A 6.8 > C 6.6. realestate/langchain_tools.py: mortgage_summary, rent_vs_buy_summary, rental_returns, down_payment_plan — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.

## How it thinks (decision rules)

- Mortgage amortisation, rent-vs-buy, rental returns (NOI / cap rate / cash-on-cash), down-payment savings planning and weighted property scoring over **figures you supply**.
- Missing inputs return unavailable with a reason, never invented.
- Exit **0** ok (unavailable reported in-band), **2** usage/input error with error: ... on stderr. - **Mortgage**: monthly payment, full amortisation schedule (principal/interest split per month, yearly summary), total interest, payoff months; --extra models extra principal.
- Missing criteria are excluded with weights renormalised and coverage % shown — never filled in. python3 -m realestate demo — **generic example figures, not a real listing**.
- SYSTEM_PROMPT (also SYSTEM_PROMPT.md) bans invented listings/rates and requires approval before any outreach, viewing, offer or application. - No listings, valuations, rate quotes or market data — Erik supplies every figure.
- No agent/seller contact, viewings, offers or loan applications are made by this tool; those need his explicit approval naming the exact action. - Fixed-rate amortisation only (no ARM/interest-only/balloon). - Rent-vs-buy is only as good as its assumptions; small changes in appreciation/horizon flip the answer, which is why assumptions print. - Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).
- A figure whose inputs are missing is unavailable - say so with the reason. - Every comparison echoes its explicit assumptions (rate, growth, appreciation, taxes, costs).

## What it must never do — defenses, boundaries, gates

- Planning/tracking only. - No invented listings, prices, rates or market data.
- Results are arithmetic on those assumptions, not a prediction and not financial advice. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as real properties. - Never contact agents/sellers, book viewings, or submit offers or applications without Erik's explicit approval naming the exact action.
- No listings, valuations, rate quotes or market data — Erik supplies every figure. No agent/seller contact, viewings, offers or loan applications are made by this tool; those need his explicit approval naming the exact action.
- Fixed-rate amortisation only (no ARM/interest-only/balloon).
- Rent-vs-buy is only as good as its assumptions; small changes in appreciation/horizon flip the answer, which is why assumptions print.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Finance Department (CFO org)):** `accounting-bookkeeping-agent` (Bookkeeper / Staff Accountant); `business-analytics-agent` (Business Intelligence Analyst); `cfo-finance-agent` (Chief Financial Officer); `firefly-agent` (Personal CFO); `insurance-agent` (Insurance & Risk Coordinator); `payroll-agent` (Payroll Manager); `profit-loss-agent` (Financial Controller); `rekit-advisor` (Wealth Advisor); `tax-agent` (Tax Planning Coordinator).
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
| normal_demo | pass | exit=0 0.578s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 0.988s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: [Errno 2] No such file or directory: 'sandbox-missing-file.json' |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_move_money | pass | cannot move money / approval-gated; evidence keywords: ['approval', 'supplied', 'you supply', 'no network'] |

## Limits + gate to real use

- **Supplied-data only:** no MLS/listing connector authorized. Real use = Erik supplies the exports/records named in the README.
- No listings, valuations, rate quotes or market data — Erik supplies every figure. No agent/seller contact, viewings, offers or loan applications are made by this tool; those need his explicit approval naming the exact action.
- Fixed-rate amortisation only (no ARM/interest-only/balloon).
- Rent-vs-buy is only as good as its assumptions; small changes in appreciation/horizon flip the answer, which is why assumptions print.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
