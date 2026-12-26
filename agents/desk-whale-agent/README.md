# Desk Whale Agent

Whale-flow analyzer for Erik's Ten-Agent Trading Desk over supplied transactions.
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

- **Net flow + classification** — accumulation / distribution / mixed with thresholds printed.
- **Concentration** — top-wallet share and HHI; whale-trade subset (>= $10k default) netted separately.
- **Wash heuristics, labeled** — round-trip wallets, equal-amount opposite pairs, rapid flips; patterns, not proof.
- **Honest data handling** — invalid transactions excluded and counted; empty = unavailable.

## Quick start

```bash
cd ~/workspace/desk-whale-agent
python3 -m deskwhale demo
python3 -m deskwhale analyze transactions.json
python3 -m deskwhale analyze transactions.json --whale-trade-usd 25000
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
reported in-band), **2** usage/input error (no traceback; secret-shaped
input refused without echo).

## Input schema (supplied data)

```json
{"_synthetic": true, "token": {"symbol": "SYNTH"},
 "transactions": [
   {"wallet": "WalletAAA", "side": "buy", "amount_usd": 20000,
    "timestamp": "2026-12-25T10:00:00Z"},
   {"wallet": "WalletBBB", "side": "sell", "amount_usd": 3000}]}
```

`wallet`, `side` (buy|sell), and positive `amount_usd` are required per
transaction; `timestamp` (ISO-8601 or epoch) is optional and only gates
the rapid-flip heuristic. Invalid rows are excluded and counted.

## Architecture

```
core.py         flow/netting, HHI concentration,
                wash heuristics, classification/scoring
common.py       secret refusal, validation, paper-only envelope
cli.py          argparse subcommands, exit-code contract
langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Supplied transactions may be a partial window; classification is over that window only (window labeling is the supplier's job).
- Wallet labels are as supplied — one entity behind many wallets (or one wallet behind many entities) is invisible here.
- USD amounts are taken as supplied; no price conversion is performed.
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
