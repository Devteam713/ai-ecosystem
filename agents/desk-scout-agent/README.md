# Desk Scout Agent

Fresh-launch discovery scorer for Erik's Ten-Agent Trading Desk over supplied DexScreener-shaped pairs.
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

- **Hard floors, fail-closed** — liquidity $25k / volume $10k / market cap $50k / minimum age.
- **Fresh vs strict age** — 1h fresh-launch default, `--strict` restores the 24h meme-desk rule (see note below).
- **0–100 scoring + ranking** with per-part breakdown and desk verdict per candidate.
- **Dislocation flags** — thin liquidity (mcap/liq > 20x), extreme 24h moves, cross-pair price spread.

## Quick start

```bash
cd ~/workspace/desk-scout-agent
python3 -m deskscout demo
python3 -m deskscout scan pairs.json
python3 -m deskscout scan pairs.json --strict
python3 -m deskscout scan pairs.json --min-age-hours 6 --now 2026-12-25T12:00:00Z
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
reported in-band), **2** usage/input error (no traceback; secret-shaped
input refused without echo).

## Age rule — fresh-launch vs the 24h meme-desk rule (read this)

The older meme desk required a **24h minimum age** before a token was
eligible. A fresh-launch scout with a 24h floor sees nothing fresh, so
this seat defaults to **fresh-launch mode: `min_age_hours = 1`**. That
is a deliberate tension, not an oversight: earlier discovery means more
rug/whale unknowns, which is exactly why the rug, whale, sniper, and
risk seats still gate every candidate before the chief can approve a
paper fill. Use `--strict` (or `--min-age-hours 24`) to restore the
24h meme-desk rule; the mode used is printed on every output.

## Input schema (supplied data)

DexScreener-shaped (a flat simplified shape is also accepted):

```json
{"_synthetic": true, "pairs": [{
  "chainId": "solana", "dexId": "raydium", "pairAddress": "...",
  "baseToken": {"symbol": "SYNTH", "address": "..."},
  "priceUsd": "0.001", "liquidity": {"usd": 120000},
  "volume": {"h24": 80000}, "marketCap": 600000,
  "pairCreatedAt": 1798189200000,
  "txns": {"h24": {"buys": 300, "sells": 200}},
  "priceChange": {"h24": 25.0, "h1": 3.0}}]}
```

`priceUsd` as a string is ignored for scoring (numeric fields drive the
floors); supply numbers for liquidity/volume/marketCap. **Missing floor
fields reject the pair as unavailable.**

## Architecture

```
core.py         pair normalization, floors, age modes,
                scoring, dislocation flags, ranking
common.py       secret refusal, validation, paper-only envelope
cli.py          argparse subcommands, exit-code contract
langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Scores are heuristics over supplied snapshot fields; a supplied pair can be stale or wrong and the scout cannot tell.
- Buy-pressure component is 0 (labeled unavailable) when txns data is missing; the pair can still pass floors.
- Age uses supplied pairCreatedAt against --now (default: current time); demo pins --now for stable synthetic ages.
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
