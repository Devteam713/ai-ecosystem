# Desk Exit Agent

**Decide exits on supplied open paper positions - take-profit +40%, trailing stop 35% from the peak, hard stop -20%, maximum hold 72 hours - and lay out the partial scale-out plan.** Evaluates a supplied position plus current/peak price and hold time; never places, signs, or sends an order. Missing price or hold data fails closed as unavailable, never as a clean hold. Python 3.12, standard library only; no network. Original code.

**Paper-first - hard boundary.** Department: Trading Desk. Team: Ten-Agent Trading Desk (agent 7 of 10). Nothing here places, signs, sends, or posts anything; every output carries `paper_only: true`, `signed: false`, `sent: false`. Nothing is a profit promise. The bundled example is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/desk-exit-agent
python3 -m deskexit demo
python3 -m deskexit evaluate --file position.json
python3 -m deskexit evaluate --symbol SYNTH --entry 1.00 --current 1.45 --peak 1.60 --qty 100 --held-hours 10
python3 -m deskexit plan --entry 1.00 --qty 100
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable checks reported in-band), **2** usage/input error (no traceback; secret-shaped input refused without echo).

## Input schema (supplied data)

```json
{"symbol":"SYNTH","side":"long","entry_price":1.0,"current_price":1.45,"peak_price":1.6,"qty":100,"held_hours":10}
```

Missing required data fails closed (veto / unavailable / refused verdict in-band), never an invented default.

## Decision rules

- Take-profit: P&L >= +40% triggers EXIT_TAKE_PROFIT
- Trailing: drawdown >= 35% from the supplied peak (peak must be in profit) triggers EXIT_TRAILING_STOP
- Hard stop: P&L <= -20% triggers EXIT_STOP_LOSS
- Max hold: held >= 72h triggers EXIT_MAX_HOLD
- Precedence when several fire: stop > trailing > max-hold > take-profit; all triggered rules are listed
- Missing entry/current/qty/held time = UNAVAILABLE_FAIL_CLOSED; missing peak makes the trailing check unavailable, not passed

## Architecture

```
deskexit/core.py   decision logic (pure stdlib arithmetic)
deskexit/cli.py    argparse subcommands, exit-code contract
deskexit/langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Supplied-data only: entry/current/peak prices and hold time come from Erik/the desk; no live price feed is connected. Peak must be the favorable extreme since entry or the trailing math is only as good as the number supplied. Fees/slippage are not modeled in trigger prices.
- Paper-first: any live feed, account, or order path is a named gate for Erik, not built or claimed here; keys would live in env/secret storage, never in this repo or chat.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: feedback-driven adaptation, **not** ML. See `AGENT.md` for its job, boundaries, and handoffs.
