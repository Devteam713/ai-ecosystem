# Desk Signal Agent - AGENT.md

## Its job - what this agent is supposed to do

**Score supplied trade candidates on momentum, volume, and liquidity trend, refuse overextended moves (>+50%), and expire stale signals.** A strong score makes a paper candidate only - desk-risk-agent still holds the absolute veto and Erik decides any real action. Missing or stale data fails closed as a refusal, never a guessed signal. Python 3.12, standard library only; no network, no orders. Original code.

Specific duties:
- Score momentum (40) + volume (30) + liquidity (30) from supplied candidate data, components shown
- Refuse overextended candidates (move > +50%), illiquid candidates, and expired signals outright
- Stamp every signal with its age, TTL, and minutes to expiry

**Agent:** `desk-signal-agent` (Ten-Agent Trading Desk, agent 9 of 10)
**Role:** Signal Scorer: momentum / volume / liquidity (paper-first)
**Department:** Trading Desk (CIO org)  
**Team:** Ten-Agent Trading Desk Team  
**Data source:** supplied - data Erik/the desk supplies; no live feed, account, or connector is built or claimed
**Last live run:** none recorded (not live-connected yet)

## How it works

```bash
cd ~/workspace/desk-signal-agent
python3 -m desksignal demo
python3 -m desksignal evaluate --file candidate.json
python3 -m desksignal evaluate --symbol SYNTH --price 1.20 --momentum-pct 24 --volume-ratio 2.6 --liquidity-usd 250000 --liquidity-trend-pct 16 --age-minutes 5
python3 -m unittest discover -s tests -v
```

LangChain tools: `evaluate_signal`.

- JSON on stdout. Exit codes: **0** ok (unavailable checks in-band), **2** usage/input error, no traceback.
- Every output carries `paper_only: true`, `signed: false`, `sent: false`.
- Input JSON schema is documented in `README.md`.

## How it thinks (decision rules)

- Score 0-100: momentum 40 (move -10%..+30% maps 0..40), volume 30 (ratio 0.5x..3x maps 0..30), liquidity 30 (depth above the floor 15 + trend -10%..+20% maps 0..15)
- Overextended: supplied momentum or window move > +50% = REFUSED_OVEREXTENDED regardless of score (exactly +50% is scored, not refused)
- Expiry: signal age > TTL (default 30 min) = REFUSED_EXPIRED; missing age/timestamp fails closed (freshness unverifiable)
- Liquidity below the floor (default $25,000) = REFUSED_ILLIQUID; spread > 5% refuses, > 2% warns
- Verdict: >=70 STRONG_PAPER_CANDIDATE, 50-69 WATCH, <50 NO_SIGNAL; missing core data = REFUSED_INSUFFICIENT_DATA
- Every candidate still requires desk-risk-agent approval; a signal is never an order

## What it must never do - defenses, boundaries, gates

- Never place, sign, or send an order; candidates are paper only and risk holds the veto
- Never chase an overextended (>+50%) or expired signal
- Never invent price, volume, or liquidity; missing data refuses
- Secret-shaped input is refused without echo
- Synthetic/example data is called synthetic every time quoted

## When to hand off

- **To Erik (owner):** any real-money decision, any account/key/feed tap, any live-trading call.
- **To teammates (Ten-Agent Trading Desk Team):** desk-risk-agent (absolute veto on every candidate), desk-sentiment-agent (buzz context), desk-journal-agent (log signals and verdicts), Erik (any real trade).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback -1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.

## Sandbox scenario results

Build-time self-checks (full sandbox battery runs in the daily fleet cycle): demo exit 0 synthetic-labeled; test suite green (count in the build report); malformed command exit 2 with no traceback; secret-shaped input refused without echo; no socket/urllib/requests/subprocess/eval imports in agent code.

## Limits + gate to real use

- Supplied-data only: price/momentum/volume/liquidity come from Erik/the desk; no market feed is connected. Momentum may be supplied directly or derived from a supplied closes series (window move). Score weights, TTL, and liquidity floor are desk defaults (TTL/floor adjustable per run).
- Bundled demo data is synthetic and labeled; missing data is `unavailable`/fail-closed, never invented. Paper-first: live trading would need Erik's explicit gate, keys, and limits - none are built here.

## Related files

- `README.md` - full usage, input schema, honest limits
- `SYSTEM_PROMPT.md` - operating instructions and hard boundaries
- `LEARNING.md` - learning-loop wiring

_Added 2026-12-25. Data-source status: supplied. Not pushed or fleet-indexed by this build._
