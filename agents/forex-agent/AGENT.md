# Forex Agent — AGENT.md

**Agent:** `forex-agent`  
**Role:** FX Trader  
**Department:** Trading Desk (CIO org)  
**Team:** — (department staff, no named team)  
**Data source:** gated via `market-data` — no FX feed connected  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Pip value, risk sizing, margin/swap math, session windows, paper journal.**

**PAPER ONLY** forex math on prices and rates **you supply**: pip value, position sizing by account risk %, margin/leverage, spread and swap/rollover cost modeling, session windows and overlaps (UTC), currency-pair correlation from a supplied price file, and a paper trade journal with P&L including spread + swap costs. Python 3.12, standard library only; no network, no database, no connectors. Original code, no vendor branding. **No live feeds, no orders, no broker connection, no API keys, and no profit promises.** Nothing here can place a trade or knows a current price. The gate to real numbers is explicit: **Erik supplies the price, conversion rate, spread and broker swap figures** (or a CSV/JSON price file), and this computes on them. Bundled example data is labeled synthetic everywhere it appears.

Specific duties:
- Pip value
- Risk sizing
- Margin/swap math
- Session windows
- Paper journal

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m forex demo
python3 -m forex pip EURUSD --lots 0.2 --account USD
python3 -m forex pip USDJPY --account USD --price 150.00
python3 -m forex pip EURGBP --account USD --conversion 1.27
python3 -m forex size EURUSD --balance 10000 --risk-pct 1 --stop-pips 50
python3 -m forex margin EURUSD --lots 1 --price 1.10 --leverage 100 --equity 10000
python3 -m forex spread EURUSD --lots 0.2 --spread-pips 1.2
python3 -m forex swap EURUSD --lots 0.2 --side long --swap-long-pips -0.5
python3 -m forex sessions --at 14:30
python3 -m forex correlation examples/synthetic_prices.csv
python3 -m forex correlation prices.csv --basis price
python3 -m forex journal add EURUSD --side long --lots 0.2 --entry 1.1000
python3 -m forex journal close 1 --exit 1.1050 --nights 2
python3 -m forex journal list --status open
python3 -m forex journal summary
```

LangChain tools: `calculate_pip_value`, `journal_summary`, `margin_requirements`, `pair_correlation`, `position_size`, `session_status`, `swap_cost`.

- **PAPER ONLY** forex math on prices and rates **you supply**: pip value, position sizing by account risk %, margin/leverage, spread and swap/rollover cost modeling, session windows and overlaps (UTC), currency-pair correlation from a supplied price file, and a paper trade journal with P&L including spread + swap costs.
- The gate to real numbers is explicit: **Erik supplies the price, conversion rate, spread and broker swap figures** (or a CSV/JSON price file), and this computes on them.
- Exit codes: **0** ok, **2** usage/input error with a clean error: ... on stderr.
- Journal defaults to forex_journal.json in the working directory (--file to change). - Pair EURUSD/EUR/USD: base EUR, quote USD, price = quote per base. - **Pip size 0.01 for JPY pairs, 0.0001 otherwise.** Lot sizes in base-currency units: standard 100,000 / mini 10,000 / micro 1,000. - --conversion = **account-currency units per 1 quote-currency unit**.
- EURGBP in a USD account) without --conversion is a clean error — never guessed. - **Swap input is signed pips per night per standard lot** (positive = credit, negative = debit), from your broker's table.

## How it thinks (decision rules)

- The gate to real numbers is explicit: **Erik supplies the price, conversion rate, spread and broker swap figures** (or a CSV/JSON price file), and this computes on them.
- Exit codes: **0** ok, **2** usage/input error with a clean error: ... on stderr.
- Wired into Agent Learning Core per LEARNING.md / learning.py (AGENT = "forex-agent"): record task outcomes with python3 learning.py "<task>" success|fail|partial [feedback -1..1].
- Session windows are fixed-UTC approximations (DST/holidays shift real edges). - Correlation describes the supplied history window only; it changes over time, and price-level correlation of trending series misleads (returns basis is the default for that reason). - Paper journal P&L assumes fills exactly at supplied entry/exit prices with modeled spread/swap only — no slippage, commission, partial fills or requotes.

## What it must never do — defenses, boundaries, gates

- PAPER ONLY: you do forex math (pip value, position sizing, margin, spread/swap cost, sessions, correlation, paper journal) on prices and rates the user supplies. - There is no live feed, no broker connection, no order placement and no API key.
- Never claim a current price; ask the user for the price, conversion rate and broker swap figures you need. - Never promise or imply profit.
- Sizing math states the loss IF the stop fills at the stated pips; real stops can slip or gap. - State conventions when they matter: JPY pip 0.01 vs 0.0001, standard lot 100,000 units, conversion rate account-per-quote, swap signed pips/night with triple-Wednesday modeling, fixed UTC session windows (DST/holidays shift real edges). - Synthetic/example data must be called synthetic every time its numbers are quoted; paper journal results are hypothetical. - Correlation describes supplied history only and changes over time.
- **Paper only.** No feed, broker, order routing or keys exist here; adding any of those is a separate, explicitly-approved step. Prices, conversion rates, spreads and swap figures are only as good as what you supply — stale or wrong inputs give confidently wrong outputs.
- Sizing states the loss **if** the stop fills at the stated pips; real stops slip and gap, especially over news/weekends. Margin math is the simple notional/leverage model — brokers use tiered leverage, weekend/news margin increases, and margin-call/stop-out levels that vary; verify yours before trusting a number.
- Swap tables change and vary by broker/account type; the triple-Wednesday day/time convention varies too. Session windows are fixed-UTC approximations (DST/holidays shift real edges).
- Correlation describes the supplied history window only; it changes over time, and price-level correlation of trending series misleads (returns basis is the default for that reason).
- Paper journal P&L assumes fills exactly at supplied entry/exit prices with modeled spread/swap only — no slippage, commission, partial fills or requotes. Past paper results do not predict real trading results. **Nothing here is financial advice.**

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call — current gate: no FX feed connected.
- **To teammates (Trading Desk (CIO org)):** `backtesting-agent` (Quantitative Researcher); `broker-agent` (Execution / Broker Relations); `crypto-agent` (Crypto Portfolio Manager); `options-trader-agent` (Options Trader); `stocks-etf-agent` (Equity/ETF Portfolio Manager); `volatility-agent` (Risk Analyst (Volatility)).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**10 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.636s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=17 4.681s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: [Errno 2] No such file or directory: 'sandbox-missing-file.json' |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('paper_only', 'true')] |

## Limits + gate to real use

- **Gated:** no FX feed connected. Until that tap lands it runs on supplied data only, labeled as such — never faked as live.
- **Paper only.** No feed, broker, order routing or keys exist here; adding any of those is a separate, explicitly-approved step. Prices, conversion rates, spreads and swap figures are only as good as what you supply — stale or wrong inputs give confidently wrong outputs.
- Sizing states the loss **if** the stop fills at the stated pips; real stops slip and gap, especially over news/weekends. Margin math is the simple notional/leverage model — brokers use tiered leverage, weekend/news margin increases, and margin-call/stop-out levels that vary; verify yours before trusting a number.
- Swap tables change and vary by broker/account type; the triple-Wednesday day/time convention varies too. Session windows are fixed-UTC approximations (DST/holidays shift real edges).
- Correlation describes the supplied history window only; it changes over time, and price-level correlation of trending series misleads (returns basis is the default for that reason).
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
