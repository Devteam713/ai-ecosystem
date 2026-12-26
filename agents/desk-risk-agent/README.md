# Desk Risk Agent

**Veto any proposed paper trade that breaks a desk risk cap - the veto is absolute and cannot be overridden by another agent.** Checks a supplied proposal against per-trade risk 1% of bankroll, single-position cap 5%, total exposure cap 15%, daily-loss lockout at -2%, maximum 3 open positions, and supplied correlation / sector concentration. Missing data fails closed: an incomplete proposal is vetoed, never approved by default. Python 3.12, standard library only; no network, no orders, no signing. Original code.

**Paper-first - hard boundary.** Department: Trading Desk. Team: Ten-Agent Trading Desk (agent 6 of 10). Nothing here places, signs, sends, or posts anything; every output carries `paper_only: true`, `signed: false`, `sent: false`. Nothing is a profit promise. The bundled example is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/desk-risk-agent
python3 -m deskrisk demo
python3 -m deskrisk limits
python3 -m deskrisk evaluate --file proposal.json
python3 -m deskrisk evaluate --bankroll 10000 --symbol SYNTH --sector memes --notional 400 --stop-loss-pct 20 --daily-pnl-pct -0.5 --correlation 0.2 --existing-json '[]'
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable checks reported in-band), **2** usage/input error (no traceback; secret-shaped input refused without echo).

## Input schema (supplied data)

```json
{"bankroll":10000,"symbol":"SYNTH","sector":"memes","proposed_notional":400,"stop_loss_pct":20,"daily_pnl_pct":-0.5,"correlation_to_portfolio":0.2,"existing_positions":[{"symbol":"OTHER","sector":"memes","notional":300}]}
```

Missing required data fails closed (veto / unavailable / refused verdict in-band), never an invented default.

## Decision rules

- Per-trade risk = notional x stop-loss % must be <= 1% of bankroll
- Single position (incl. existing same symbol) <= 5% of bankroll; total exposure after the trade <= 15%; same-sector <= 10%
- Daily P&L <= -2% of bankroll = lockout: every new trade vetoed
- 3 open positions already = veto for any new symbol
- Supplied correlation to portfolio >= 0.70 vetoes; 0.50-0.69 warns
- Any missing required field (bankroll, notional, stop, daily P&L, existing positions, correlation/sector when positions are open) fails closed as a veto

## Architecture

```
deskrisk/core.py   decision logic (pure stdlib arithmetic)
deskrisk/cli.py    argparse subcommands, exit-code contract
deskrisk/langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Supplied-data only: bankroll, positions, correlation, and daily P&L are whatever Erik/the desk supplies; this agent cannot see an account. Correlation is a supplied number, not computed from price history. Caps are desk defaults fixed in code (1%/5%/15%, -2% lockout, 3 positions, sector 10%, corr 0.70).
- Paper-first: any live feed, account, or order path is a named gate for Erik, not built or claimed here; keys would live in env/secret storage, never in this repo or chat.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: feedback-driven adaptation, **not** ML. See `AGENT.md` for its job, boundaries, and handoffs.
