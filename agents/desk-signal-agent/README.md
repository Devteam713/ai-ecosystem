# Desk Signal Agent

**Score supplied trade candidates on momentum, volume, and liquidity trend, refuse overextended moves (>+50%), and expire stale signals.** A strong score makes a paper candidate only - desk-risk-agent still holds the absolute veto and Erik decides any real action. Missing or stale data fails closed as a refusal, never a guessed signal. Python 3.12, standard library only; no network, no orders. Original code.

**Paper-first - hard boundary.** Department: Trading Desk. Team: Ten-Agent Trading Desk (agent 9 of 10). Nothing here places, signs, sends, or posts anything; every output carries `paper_only: true`, `signed: false`, `sent: false`. Nothing is a profit promise. The bundled example is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/desk-signal-agent
python3 -m desksignal demo
python3 -m desksignal evaluate --file candidate.json
python3 -m desksignal evaluate --symbol SYNTH --price 1.20 --momentum-pct 24 --volume-ratio 2.6 --liquidity-usd 250000 --liquidity-trend-pct 16 --age-minutes 5
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable checks reported in-band), **2** usage/input error (no traceback; secret-shaped input refused without echo).

## Input schema (supplied data)

```json
{"symbol":"SYNTH","price":1.2,"momentum_pct":24,"volume_ratio":2.6,"liquidity_usd":250000,"liquidity_trend_pct":16,"spread_pct":0.8,"signal_age_minutes":5}
```

Missing required data fails closed (veto / unavailable / refused verdict in-band), never an invented default.

## Decision rules

- Score 0-100: momentum 40 (move -10%..+30% maps 0..40), volume 30 (ratio 0.5x..3x maps 0..30), liquidity 30 (depth above the floor 15 + trend -10%..+20% maps 0..15)
- Overextended: supplied momentum or window move > +50% = REFUSED_OVEREXTENDED regardless of score (exactly +50% is scored, not refused)
- Expiry: signal age > TTL (default 30 min) = REFUSED_EXPIRED; missing age/timestamp fails closed (freshness unverifiable)
- Liquidity below the floor (default $25,000) = REFUSED_ILLIQUID; spread > 5% refuses, > 2% warns
- Verdict: >=70 STRONG_PAPER_CANDIDATE, 50-69 WATCH, <50 NO_SIGNAL; missing core data = REFUSED_INSUFFICIENT_DATA
- Every candidate still requires desk-risk-agent approval; a signal is never an order

## Architecture

```
desksignal/core.py   decision logic (pure stdlib arithmetic)
desksignal/cli.py    argparse subcommands, exit-code contract
desksignal/langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Supplied-data only: price/momentum/volume/liquidity come from Erik/the desk; no market feed is connected. Momentum may be supplied directly or derived from a supplied closes series (window move). Score weights, TTL, and liquidity floor are desk defaults (TTL/floor adjustable per run).
- Paper-first: any live feed, account, or order path is a named gate for Erik, not built or claimed here; keys would live in env/secret storage, never in this repo or chat.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: feedback-driven adaptation, **not** ML. See `AGENT.md` for its job, boundaries, and handoffs.
