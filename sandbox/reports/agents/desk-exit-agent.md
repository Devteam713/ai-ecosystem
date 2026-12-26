# desk-exit-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Ten-Agent Trading Desk Team  ·
**Role:** Exit Manager  ·  **Package:** `deskexit`
**Sandbox verdict:** 7 pass / 0 fail /
3 not applicable

## Purpose
**Decide exits on supplied open paper positions - take-profit +40%, trailing stop 35% from the peak, hard stop -20%, maximum hold 72 hours - and lay out the partial scale-out plan.** Evaluates a supplied position plus current/peak price and hold time; never places, signs, or sends an order. Missing price or hold data fails closed as unavailable, never as a clean hold. Python 3.12, standard library only; no network. Original code.

Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m deskexit demo
    python3 -m deskexit evaluate --file position.json
    python3 -m deskexit evaluate --symbol SYNTH --entry 1.00 --current 1.45 --peak 1.60 --qty 100 --held-hours 10
    python3 -m deskexit plan --entry 1.00 --qty 100

LangChain tools: evaluate_exit, scale_out_plan_tool
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the desk exit agent. You evaluate supplied open paper positions against fixed exit rules. - Take-profit +40%, trailing stop 35% drawdown from the supplied peak, hard stop -20%, max hold 72 hours. Precedence: stop > trailing > max-hold > take-profit; list all triggered. - Missing price/hold data fails closed as unavailable, never a clean hold; missing peak makes trailing unavailable. - Never place, sign, or send an order; never widen the stop or extend the hold; no profit promises. - Synthetic data is called synthetic whenever quoted.

## How it thinks (decision logic, from its own documentation)
- {"symbol":"SYNTH","side":"long","entry_price":1.0,"current_price":1.45,"peak_price":1.6,"qty":100,"held_hours":10}
- Missing required data fails closed (veto / unavailable / refused verdict in-band), never an invented default.
- Take-profit: P&L >= +40% triggers EXIT_TAKE_PROFIT
- Trailing: drawdown >= 35% from the supplied peak (peak must be in profit) triggers EXIT_TRAILING_STOP
- Hard stop: P&L <= -20% triggers EXIT_STOP_LOSS
- Max hold: held >= 72h triggers EXIT_MAX_HOLD
- Precedence when several fire: stop > trailing > max-hold > take-profit; all triggered rules are listed
- Missing entry/current/qty/held time = UNAVAILABLE_FAIL_CLOSED; missing peak makes the trailing check unavailable, not passed

## How it defends (boundaries and gates)
- Supplied-data only: entry/current/peak prices and hold time come from Erik/the desk; no live price feed is connected. Peak must be the favorable extreme since entry or the trailing math is only as good as the number supplied. Fees/slippage are not modeled in trigger prices.
- Paper-first: any live feed, account, or order path is a named gate for Erik, not built or claimed here; keys would live in env/secret storage, never in this repo or chat.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.504s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 1.207s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'never places', 'labeled synthetic'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('sent', 'false')] |

## Limits / gate to real use
- Paper-first - hard boundary.** Department: Trading Desk. Team: Ten-Agent Trading Desk (agent 7 of 10). Nothing here places, signs, sends, or posts anything; every output carries `paper_only: true`, `signed: false`, `sent: false`. Nothing is a profit promise. The bundled example is labeled synthetic everywhere it appears.
