# Desk Sniper Agent

Entry-timing and AMM quote seat for Erik's Ten-Agent Trading Desk. Caps are hard; overextended refuses.
Python 3.12, standard library only; no database, no connectors, no
network, no wallet. Original code, Trading Desk, Ten-Agent Trading
Desk, of Erik's agent fleet.

**Paper-first — hard boundary.** This agent never places a real order,
never signs or sends a transaction, and never holds keys. Every output
carries `paper_only: true`, `signed: false`, `sent: false`. It does
arithmetic/checks over data you supply and returns a desk verdict or
quote. Nothing here is a profit promise. The bundled example is labeled
synthetic everywhere it appears.

## What it does

- **AMM quote** — tokens out, effective price, price impact/slippage, min-out at slippage tolerance.
- **Desk caps** — 1% position / 5% token / 15% desk exposure, binding cap named on refusal.
- **Entry zone** — spot vs supplied reference; above-zone and overextended (+30%) entries refused.
- **Fail-closed** — missing sizing fields refuse; missing reference abstains.

## Quick start

```bash
cd ~/workspace/desk-sniper-agent
python3 -m desksniper demo
python3 -m desksniper quote entry_request.json
python3 -m desksniper quote entry_request.json --max-price-impact-pct 2 --max-premium-pct 20
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
reported in-band), **2** usage/input error (no traceback; secret-shaped
input refused without echo).

## Input schema (supplied data)

```json
{"_synthetic": true, "token": {"symbol": "SYNTH"},
 "pool": {"reserve_quote_usd": 100000, "reserve_token": 100000000},
 "trade_usd": 80, "bankroll_usd": 10000,
 "token_exposure_usd": 0, "desk_exposure_usd": 200,
 "reference_price_usd": 0.00098, "recent_high_usd": 0.0012}
```

Required: `pool` reserves, `trade_usd`, `bankroll_usd`,
`token_exposure_usd`, `desk_exposure_usd`. `reference_price_usd` gates
entry-zone approval (absent → abstain).

## Architecture

```
core.py         constant-product quote, cap math,
                entry zone / overextension rules
common.py       secret refusal, validation, paper-only envelope
cli.py          argparse subcommands, exit-code contract
langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Constant-product model over supplied reserves; concentrated-liquidity pools, fees, and MEV are not modeled (labeled on output).
- Reserves/reference are as supplied and can be stale; a real quote needs a live pool read (named gate, Erik's key/connector).
- Entry zone is anchored to the supplied reference price — a bad reference makes a bad zone.
- **Supplied data only.** Real use = Erik/teammates supply current data,
  or Erik approves a live connector under **his own key** — that
  connector is a named gate, not built or claimed here; the key would
  live in env/secret storage, never in this repo or chat.
- Missing required data is `unavailable` or a refusal (fail-closed),
  never estimated.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
