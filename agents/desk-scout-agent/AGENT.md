# Desk Scout Agent — AGENT.md

**Agent:** `desk-scout-agent`
**Role:** Desk Scout — fresh-launch discovery and scoring
**Department:** Trading Desk (CIO org)  
**Team:** Ten-Agent Trading Desk Team  
**Data source:** supplied — Erik (or a teammate agent) supplies the input
JSON; any live feed/API under Erik's own key is a named gate, not built
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Find fresh launches worth the desk's attention: score supplied DexScreener-shaped pairs against hard floors (liquidity, volume, market cap, minimum age), rank the survivors, and flag price/liquidity dislocation — a scout approve is a candidate for the other seats, never a buy.**
Python 3.12, standard library only; no database, no connectors, no
network, no wallet. Original code. **Paper-first: every output carries
`paper_only: true`, `signed: false`, `sent: false`.**

Specific duties:
- Apply floors fail-closed: liquidity >= $25k, 24h volume >= $10k, market cap >= $50k (fdv fallback labeled)
- Enforce minimum pair age: 1h fresh-launch default, 24h strict mode (meme-desk rule), configurable
- Score survivors 0-100 (liquidity, turnover, market cap, buy pressure, age, dislocation) and rank them
- Flag thin-liquidity (mcap/liquidity > 20x), extreme moves, and cross-pair price dislocation
- Reject pairs with missing floor data as unavailable — never estimate a floor field

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m deskscout demo
python3 -m deskscout scan pairs.json
python3 -m deskscout scan pairs.json --strict
python3 -m deskscout scan pairs.json --min-age-hours 6 --now 2026-12-25T12:00:00Z
```

LangChain tools: `scout_scan`.

- JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
  reported in-band), **2** usage/input error, no traceback.
- Input JSON schema is documented in `README.md`.

## Age rule — fresh-launch vs the 24h meme-desk rule (read this)

The older meme desk required a **24h minimum age** before a token was
eligible. A fresh-launch scout with a 24h floor sees nothing fresh, so
this seat defaults to **fresh-launch mode: `min_age_hours = 1`**. That
is a deliberate tension, not an oversight: earlier discovery means more
rug/whale unknowns, which is exactly why the rug, whale, sniper, and
risk seats still gate every candidate before the chief can approve a
paper fill. Use `--strict` (or `--min-age-hours 24`) to restore the
24h meme-desk rule; the mode used is printed on every output.

## How it thinks (decision rules)

- Floors: liquidity >= $25k, volume h24 >= $10k, market cap >= $50k, age >= min_age_hours (default 1, strict 24).
- Missing liquidity/volume/market-cap/creation-time = rejected as unavailable (fail-closed).
- Score parts: liquidity 25, turnover 20, market cap 15, buy pressure 15, age 10, dislocation 15.
- Verdict per candidate: approve >= 70, abstain 50-69, reject < 50 (floors already passed).
- Cross-pair dislocation: same token priced >5% apart across supplied pairs is flagged.

## What it must never do — defenses, boundaries, gates

- Never present a candidate as a buy signal; rug/whale/sniper/risk seats gate it first.
- Never lower floors silently — floor overrides are explicit flags echoed on the output.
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

- **To teammates (Ten-Agent Trading Desk Team):** ranked candidates go to `desk-rug-agent`, `desk-whale-agent`, `desk-sniper-agent`; their verdicts plus Risk go to `desk-chief-agent`.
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

- Scores are heuristics over supplied snapshot fields; a supplied pair can be stale or wrong and the scout cannot tell.
- Buy-pressure component is 0 (labeled unavailable) when txns data is missing; the pair can still pass floors.
- Age uses supplied pairCreatedAt against --now (default: current time); demo pins --now for stable synthetic ages.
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
