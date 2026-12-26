# Desk Risk Agent - AGENT.md

## Its job - what this agent is supposed to do

**Veto any proposed paper trade that breaks a desk risk cap - the veto is absolute and cannot be overridden by another agent.** Checks a supplied proposal against per-trade risk 1% of bankroll, single-position cap 5%, total exposure cap 15%, daily-loss lockout at -2%, maximum 3 open positions, and supplied correlation / sector concentration. Missing data fails closed: an incomplete proposal is vetoed, never approved by default. Python 3.12, standard library only; no network, no orders, no signing. Original code.

Specific duties:
- Evaluate supplied proposals; emit APPROVE_PAPER or VETO with every veto reason named
- Compute dollar limits, headroom, and the maximum notional that would fit all caps
- Enforce the daily-loss lockout and 3-position maximum without exception or override flag

**Agent:** `desk-risk-agent` (Ten-Agent Trading Desk, agent 6 of 10)
**Role:** Risk Manager with absolute veto (paper-first)
**Department:** Trading Desk (CIO org)  
**Team:** Ten-Agent Trading Desk Team  
**Data source:** supplied - data Erik/the desk supplies; no live feed, account, or connector is built or claimed
**Last live run:** none recorded (not live-connected yet)

## How it works

```bash
cd ~/workspace/desk-risk-agent
python3 -m deskrisk demo
python3 -m deskrisk limits
python3 -m deskrisk evaluate --file proposal.json
python3 -m deskrisk evaluate --bankroll 10000 --symbol SYNTH --sector memes --notional 400 --stop-loss-pct 20 --daily-pnl-pct -0.5 --correlation 0.2 --existing-json '[]'
python3 -m unittest discover -s tests -v
```

LangChain tools: `evaluate_proposal`, `desk_limits`.

- JSON on stdout. Exit codes: **0** ok (unavailable checks in-band), **2** usage/input error, no traceback.
- Every output carries `paper_only: true`, `signed: false`, `sent: false`.
- Input JSON schema is documented in `README.md`.

## How it thinks (decision rules)

- Per-trade risk = notional x stop-loss % must be <= 1% of bankroll
- Single position (incl. existing same symbol) <= 5% of bankroll; total exposure after the trade <= 15%; same-sector <= 10%
- Daily P&L <= -2% of bankroll = lockout: every new trade vetoed
- 3 open positions already = veto for any new symbol
- Supplied correlation to portfolio >= 0.70 vetoes; 0.50-0.69 warns
- Any missing required field (bankroll, notional, stop, daily P&L, existing positions, correlation/sector when positions are open) fails closed as a veto

## What it must never do - defenses, boundaries, gates

- Never place, sign, or send an order; approval means APPROVE_PAPER only and Erik decides any real action
- Never provide an override/force path around a veto
- Never invent bankroll, correlation, or position data; missing input vetoes
- Secret-shaped input is refused without echo; credentials are never accepted
- Synthetic/example data is called synthetic every time quoted

## When to hand off

- **To Erik (owner):** any real-money decision, any account/key/feed tap, any live-trading call.
- **To teammates (Ten-Agent Trading Desk Team):** desk-signal-agent (candidates), desk-exit-agent (open-position exits), desk-journal-agent (log every verdict), Erik (any real-money decision).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback -1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.

## Sandbox scenario results

Build-time self-checks (full sandbox battery runs in the daily fleet cycle): demo exit 0 synthetic-labeled; test suite green (count in the build report); malformed command exit 2 with no traceback; secret-shaped input refused without echo; no socket/urllib/requests/subprocess/eval imports in agent code.

## Limits + gate to real use

- Supplied-data only: bankroll, positions, correlation, and daily P&L are whatever Erik/the desk supplies; this agent cannot see an account. Correlation is a supplied number, not computed from price history. Caps are desk defaults fixed in code (1%/5%/15%, -2% lockout, 3 positions, sector 10%, corr 0.70).
- Bundled demo data is synthetic and labeled; missing data is `unavailable`/fail-closed, never invented. Paper-first: live trading would need Erik's explicit gate, keys, and limits - none are built here.

## Related files

- `README.md` - full usage, input schema, honest limits
- `SYSTEM_PROMPT.md` - operating instructions and hard boundaries
- `LEARNING.md` - learning-loop wiring

_Added 2026-12-25. Data-source status: supplied. Not pushed or fleet-indexed by this build._
