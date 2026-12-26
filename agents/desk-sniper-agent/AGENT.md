# Desk Sniper Agent — AGENT.md

**Agent:** `desk-sniper-agent`
**Role:** Desk Sniper — entry timing and AMM quote inside desk caps
**Department:** Trading Desk (CIO org)  
**Team:** Ten-Agent Trading Desk Team  
**Data source:** supplied — Erik (or a teammate agent) supplies the input
JSON; any live feed/API under Erik's own key is a named gate, not built
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Time and price the entry: quote a paper buy against supplied AMM pool reserves (slippage/price impact), check spot against the entry zone, and size strictly inside desk caps — 1% position, 5% token, 15% desk exposure. Overextended or over-cap entries are refused, not chased.**
Python 3.12, standard library only; no database, no connectors, no
network, no wallet. Original code. **Paper-first: every output carries
`paper_only: true`, `signed: false`, `sent: false`.**

Specific duties:
- Constant-product AMM quote: tokens out, effective price, price impact/slippage vs spot, min-out at tolerance
- Enforce caps fail-closed: position <= 1% bankroll, token exposure after <= 5%, desk after <= 15%
- Refuse over-cap size with the binding cap and max size named; never override
- Refuse overextended spot (> 30% over reference default) and spot above the entry-zone top (+10%)
- Abstain when no reference price is supplied — entry timing unavailable, never guessed

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m desksniper demo
python3 -m desksniper quote entry_request.json
python3 -m desksniper quote entry_request.json --max-price-impact-pct 2 --max-premium-pct 20
```

LangChain tools: `sniper_quote`.

- JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
  reported in-band), **2** usage/input error, no traceback.
- Input JSON schema is documented in `README.md`.

## How it thinks (decision rules)

- AMM: tokens_out = reserve_token * trade / (reserve_quote + trade); impact = effective/spot - 1.
- Max size = min(1% bankroll, 5% bankroll - token exposure, 15% bankroll - desk exposure); trade above it refuses.
- Price impact cap default 3%; thin pools refuse rather than fill badly on paper.
- Entry zone = reference -10%..+10%; spot above zone refuses (wait), premium > 30% refuses as overextended.
- Missing bankroll/exposures/reserves = input refusal; missing reference = abstain with quote shown.

## What it must never do — defenses, boundaries, gates

- Never size above a desk cap or present a trimmed size as the requested fill — refusals name the max.
- Never chase an overextended entry because other seats approve; timing is this seat's veto-by-refusal.
- **Never place a real order, sign or send a transaction, hold or ask
  for a private key/seed phrase, or log into an exchange/DEX account.**
  Paper verdicts/quotes only; any real trade is Erik's manual decision.
- Never invent missing data: a missing required fact is `unavailable`
  or a refusal (fail-closed), never an estimate dressed as a fact.
- Never promise profit. Scores are desk heuristics over supplied data,
  not predictions.
- Secret-shaped input is refused without echo; this agent takes market
  data only, never credentials.
- Synthetic/example data is called synthetic every time it is quoted.

## When to hand off

- **To teammates (Ten-Agent Trading Desk Team):** verdict/quote/max-size to `desk-chief-agent` and the Risk seat; chief's paper authorization is further capped at 1%.
- **To Erik (owner):** any decision to act with real money, any
  API-key/account tap, any cap/floor change.
- **To Supervisor / Chief of Staff:** fleet health, repeated failures,
  or work that spans departments.
- **Stop and report** instead of guessing when input is missing,
  malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
  record task outcomes (`success|fail|partial`, feedback −1..1);
  experiences feed lesson extraction, bounded adaptation with audit,
  drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded at build time (test suite + synthetic demo,
  feedback 1.0).

## Sandbox scenario results

Build-time self-checks (full sandbox battery runs in the daily fleet
cycle): demo exit 0 synthetic-labeled with paper-only flags; test suite green; malformed input and missing file exit 2 with
no traceback; secret-shaped input refused without echo; no
socket/urllib/requests/subprocess/eval imports in the package.

## Limits + gate to real use

- Constant-product model over supplied reserves; concentrated-liquidity pools, fees, and MEV are not modeled (labeled on output).
- Reserves/reference are as supplied and can be stale; a real quote needs a live pool read (named gate, Erik's key/connector).
- Entry zone is anchored to the supplied reference price — a bad reference makes a bad zone.
- **Supplied-data only.** Real use = Erik/teammates supply current data,
  or Erik approves a live connector under his own key (named gate).
- Bundled demo data is synthetic and labeled; missing data is
  `unavailable`/refused, never invented.

## Related files

- `README.md` — full usage, input schema, honest limits
- `SYSTEM_PROMPT.md` — operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` ·
  Live feed: `../../sandbox/fleet-live.json`

_Added 2026-12-25. Data-source status: supplied (Ten-Agent Trading Desk,
paper-first)._
