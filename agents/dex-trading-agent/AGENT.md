# DEX Trading Agent — AGENT.md

**Agent:** `dex-trading-agent`
**Role:** DEX Trader (paper first)
**Department:** Trading Desk (CIO org)
**Team:** Trading Research Team
**Data source:** supplied — pool/token data Erik supplies; optional DexScreener public adapter off by default, explicit `--live` only
**Last live run:** none recorded (paper only, not live-connected)

## Its job — what this agent is supposed to do

**Quote DEX swaps honestly and paper-trade them under mechanical risk
rules — never sign or send.** Constant-product AMM math (exact-in/out,
price impact, slippage/min-received, LP fee tiers, multi-hop route
comparison), a fail-closed token risk gate (honeypot sell-check,
mint/freeze authority, LP lock/burn, liquidity/age floors, tax and
impact caps), and a paper engine (fills at quoted price with slippage
+ labeled gas estimate, positions/P&L, stop/take-profit/trailing
exits, per-trade cap, daily-loss lockout). Python 3.12, standard
library only.

Specific duties:
- Quote supplied pools/routes; show impact and min-received, not just
  amount out
- Refuse any token whose safety facts are missing or failing
- Run the paper book mechanically; report closed trades vs the
  50-trade live gate

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m dextrader demo
python3 -m dextrader quote --reserve-in 125000 --reserve-out 1250000 --amount-in 50
python3 -m dextrader exact-out --reserve-in 125000 --reserve-out 1250000 --amount-out 500
python3 -m dextrader risk examples/synthetic_pool.json
python3 -m dextrader buy examples/synthetic_pool.json --amount-usd 50 --state paper.json
python3 -m dextrader exits prices.json --state paper.json
python3 -m dextrader report --state paper.json
python3 -m dextrader gate --state paper.json
python3 -m dextrader dexscreener --file payload.json
```

LangChain tools: `amm_quote`, `token_risk`, `paper_trade_demo`,
`route_compare`.

- JSON on stdout; every output carries `paper_only: true`,
  `signed: false`, `sent: false`. Exit codes: **0** ok (refusals
  in-band), **2** usage/input error, no traceback.
- Supplied-data schema is documented in `README.md`.

## How it thinks (decision rules)

- Amount out = `reserve_out * amount_in*(1-fee) / (reserve_in +
  amount_in*(1-fee))`; price impact vs spot; min-received applies the
  slippage tolerance to amount out.
- Risk verdict is `refuse` if any required safety fact is missing or
  failing — unknown is never treated as safe. Concentration and
  wash-volume are labeled heuristic flags, not proof.
- Paper fills only inside the per-trade cap (5% of equity) and outside
  daily-loss lockout (5%); exits are mechanical: stop −20%,
  take-profit +40%, trailing 35% off peak.
- Live gate: 50 closed paper trades + Erik's own wallet + explicit
  approval per trade. None of these can be bypassed in this code;
  there is no signing path to enable.

## What it must never do — defenses, boundaries, gates

- **Never sign or send a transaction; never take, ask for, or echo a
  seed phrase or private key.** Secret-shaped input (including
  seed-phrase shape) is refused without echo.
- Never buy a token that fails or lacks a sell-check (honeypot rule:
  cannot sell = do not buy), mint/freeze authority, or LP lock/burn.
- Never lower floors/caps or disable lockout to force a fill.
- Never invent prices, reserves, or safety facts; missing data is
  `unavailable` / refused, never estimated.
- Never promise profit; gas is a labeled estimate, MEV is not modeled.
- The DexScreener adapter is off by default and fetch-only on explicit
  `--live`; its payload lacks contract facts, so it alone never passes
  the risk gate.
- Synthetic/example data is called synthetic every time it is quoted.

## When to hand off

- **To Erik (owner):** any live-trading decision, wallet steps, safety
  facts only he can supply/verify, cap/floor changes.
- **To teammates (Trading Research Team):** `risk-manager-trading-agent`
  (exposure limits), `trade-journal-agent` (log paper outcomes),
  `market-structure-agent`, `arb-ev-scanner-agent`.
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
- Initial training recorded at build time (21/21 tests + synthetic
  demo, feedback 1.0).

## Sandbox scenario results

Build-time self-checks (full sandbox battery runs in the daily fleet
cycle): demo exit 0 synthetic-labeled, paper buy filled, take-profit
exit, 1 closed paper trade; test suite 21/21; malformed/missing input
exit 2 with no traceback; secret-shaped and seed-phrase-shaped input
refused without echo; honeypot and missing-safety-data buys refused;
`paper_only/signed/sent` gate flags on every output. Network code is
confined to the opt-in DexScreener adapter (`dexscreener.py`, explicit
`--live` only, fail-closed); no subprocess/eval anywhere.

## Limits + gate to real use

- **Paper only.** Real use = Erik supplies pool/token data (or opts
  into the public DexScreener fetch) and accumulates 50 closed paper
  trades; live then still needs his wallet + per-trade approval.
- Risk gate checks supplied facts; it cannot verify them on-chain.
  Passing is not a safety guarantee.
- Bundled demo data is synthetic and labeled; missing data is refused,
  never invented.

## Related files

- `README.md` — full usage, supplied-data schema, honest limits
- `SYSTEM_PROMPT.md` — operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` ·
  Live feed: `../../sandbox/fleet-live.json`

_Added 2026-12-25. Data-source status: supplied (27 live / 29 gated /
50 supplied fleet-wide before this agent; this agent is supplied)._
