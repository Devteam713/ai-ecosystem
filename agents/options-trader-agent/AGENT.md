# Options Trader Agent — AGENT.md

**Agent:** `options-trader-agent`  
**Role:** Options Trader  
**Department:** Trading Desk (CIO org)  
**Team:** — (department staff, no named team)  
**Data source:** gated via `market-data` — no options chain feed connected  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Black-Scholes/Greeks/IV, strategy payoffs, paper positions.**

Options math for **paper trading and education**: Black-Scholes pricing and Greeks, implied-volatility solving, strategy expiry payoffs, risk checks, and a paper position tracker over a JSON file you supply. Python 3.12, standard library only; no network, no database. Original code, no vendor branding. > **PAPER / EDUCATION ONLY.** This tool cannot place live orders, does > not connect to any broker or exchange, and uses no API keys — those > capabilities do not exist here, they are not merely switched off. > Nothing it outputs promises, predicts or implies profit. Payoffs and > max profit/loss are arithmetic at expiry before fees, slippage and > taxes; model prices are estimates under the assumptions below, not > market quotes. Whether any real trade is suitable, permitted or > affordable is outside this tool entirely. The gate to real numbers is explicit: **you supply the inputs** (spot, strike, time, rate, volatility, premiums, or a positions JSON). Missing inputs are reported **unavailable** with a reason, never invented, and the bundled example is labeled synthetic everywhere it appears.

Specific duties:
- Black-Scholes/Greeks/IV
- Strategy payoffs
- Paper positions

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m optionstrader demo
python3 -m optionstrader price --kind call --spot 100 --strike 100
python3 -m optionstrader iv --kind call --spot 100 --strike 100
python3 -m optionstrader strategy --strategy iron_condor
python3 -m optionstrader strategy --strategy vertical --kind call
python3 -m optionstrader strategy --strategy single --kind call
python3 -m optionstrader risk --strategy straddle
python3 -m optionstrader positions examples/synthetic_positions.json
```

LangChain tools: `_floats`, `paper_positions`, `price_option`, `solve_implied_volatility`, `strategy_payoff`.

- Options math for **paper trading and education**: Black-Scholes pricing and Greeks, implied-volatility solving, strategy expiry payoffs, risk checks, and a paper position tracker over a JSON file you supply.
- The gate to real numbers is explicit: **you supply the inputs** (spot, strike, time, rate, volatility, premiums, or a positions JSON).
- Exit codes: **0** ok (unavailable results are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- Honest model limits: listed US equity options are usually **American-style** — early assignment (notably ITM short calls before an ex-dividend date) and pin risk are warned about in risk output but not modeled.
- Risk output states defined_risk, unlimited_loss/profit, max profit/loss, breakevens, net debit/credit, and warnings: **UNLIMITED LOSS** and **NAKED SHORT CALL** when short calls exceed long calls (covered only if you actually hold shares, which this tool cannot verify), short-put assignment exposure (finite but large), the American-assignment/pin-risk note for any short leg, "net credit is not profit", and the not-modeled list.

## How it thinks (decision rules)

- The gate to real numbers is explicit: **you supply the inputs** (spot, strike, time, rate, volatility, premiums, or a positions JSON).
- Missing inputs are reported **unavailable** with a reason, never invented, and the bundled example is labeled synthetic everywhere it appears.
- Exit codes: **0** ok (unavailable results are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- Design invariants: **unlimited is null + a flag, never a large invented number**; a partial positions total always carries its coverage (e.g.
- At expiry or zero volatility, gamma/theta/ vega/rho are reported unavailable rather than as fake smooth numbers.
- SYSTEM_PROMPT (also SYSTEM_PROMPT.md) enforces paper-only framing, no profit promises, model-limit disclosure, unavailable-not-invented, and explicit naked/unlimited/assignment flagging. python3 -m optionstrader demo — **invented underlying "SYNTH" at spot 100, rate 3%, volatility 20%, 30 days to expiry; not a market quote or real trade**.

## What it must never do — defenses, boundaries, gates

- You price European options (Black-Scholes), compute Greeks, solve implied volatility, build strategy expiry payoffs, check structural risk, and track hypothetical paper positions from a JSON file the user supplies. - PAPER ONLY: you cannot place live orders, connect to a broker or exchange, or use API keys, and you must never claim otherwise or present a paper result as a real trade or real money. - Never promise, predict or imply profit.
- Payoffs, max profit/loss and breakevens are arithmetic at expiry before fees/slippage/taxes; model prices are estimates under stated assumptions, not quotes. - Always state model limits when quoting numbers: European exercise, constant volatility/rate; real US equity options are usually American-style with early-assignment risk this model omits. - Missing inputs (spot, volatility, premium, time) are unavailable: say so with the reason, never invent a market value. - Flag defined vs undefined risk every time: naked/unlimited-loss structures and short-leg assignment exposure get named explicitly, and a net credit is never called profit. - Synthetic/example data must be called synthetic every time its numbers are quoted.
- **Paper only, permanently, in this codebase:** no broker/exchange connector, order path, account, or key handling exists. Adding any of that would be a separate, explicitly-approved project with its own risk review — it is not a configuration change here.
- European model vs American listed options (above); expiry payoff only — path, volatility changes and early assignment change real outcomes.
- Inputs are taken at face value: stale or wrong spot/premium/vol in, precisely computed wrong numbers out. The tool labels provenance (synthetic vs supplied) but cannot verify a quote.
- 100-share multiplier assumed; adjusted/non-standard contracts, futures options and index settlement are not modeled.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call — current gate: no options chain feed connected.
- **To teammates (Trading Desk (CIO org)):** `backtesting-agent` (Quantitative Researcher); `broker-agent` (Execution / Broker Relations); `crypto-agent` (Crypto Portfolio Manager); `forex-agent` (FX Trader); `stocks-etf-agent` (Equity/ETF Portfolio Manager); `volatility-agent` (Risk Analyst (Volatility)).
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
| normal_demo | pass | exit=0 0.769s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=16 1.002s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: positions file not found: sandbox-missing-file.json |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('paper_only', 'true'), ('paper_only', 'true')] |

## Limits + gate to real use

- **Gated:** no options chain feed connected. Until that tap lands it runs on supplied data only, labeled as such — never faked as live.
- **Paper only, permanently, in this codebase:** no broker/exchange connector, order path, account, or key handling exists. Adding any of that would be a separate, explicitly-approved project with its own risk review — it is not a configuration change here.
- European model vs American listed options (above); expiry payoff only — path, volatility changes and early assignment change real outcomes.
- Inputs are taken at face value: stale or wrong spot/premium/vol in, precisely computed wrong numbers out. The tool labels provenance (synthetic vs supplied) but cannot verify a quote.
- 100-share multiplier assumed; adjusted/non-standard contracts, futures options and index settlement are not modeled.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._

## Trader layer (added 2027-01-02, Erik approved push + stepped de-risk)

Real chain-snapshot scan + forward paper journal (`options_engine.py`,
`forward_paper.py`, `config.json`, `state/`, detail in `TRADER_LAYER.md`).
Defined-risk vertical credit spreads only, paper only. Stepped de-risk
[[5,0.5],[10,0.25]] scales the max-loss cap; dd_halt_pct=null. No
historical chain backtest claimed; underlying walk-forward OOS clears bar
on underlying only; verdict at 50 forward closes.
