# Desk Rug Agent — AGENT.md

**Agent:** `desk-rug-agent`
**Role:** Desk Rug — rug/honeypot contract-fact checks
**Department:** Trading Desk (CIO org)  
**Team:** Ten-Agent Trading Desk Team  
**Data source:** supplied — Erik (or a teammate agent) supplies the input
JSON; any live feed/API under Erik's own key is a named gate, not built
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Keep the desk out of rugs and honeypots: check supplied contract facts — mint/freeze authority, LP lock/burn, sell-check, taxes, holder concentration — and veto or refuse anything that fails. Missing facts refuse; nothing is assumed safe.**
Python 3.12, standard library only; no database, no connectors, no
network, no wallet. Original code. **Paper-first: every output carries
`paper_only: true`, `signed: false`, `sent: false`.**

Specific duties:
- Veto active mint authority (can inflate) and active freeze authority (can freeze holders)
- Veto cannot-sell (honeypot pattern) and honeypot-grade sell tax (>= 50%)
- Require LP locked+burned >= 90% (configurable) and refuse imminent unlock (< 7 days)
- Enforce tax caps (default 10% buy/sell) and holder caps (top-1 20%, top-10 50%)
- Warn/deduct for owner privileges (pause/blacklist/tax-change/proxy) and thin holder base
- Refuse when any required fact is missing — absent is not renounced, unknown is not locked

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m deskrug demo
python3 -m deskrug check contract_facts.json
python3 -m deskrug check contract_facts.json --min-lp-secured-pct 95 --max-sell-tax-pct 5
```

LangChain tools: `rug_check`.

- JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
  reported in-band), **2** usage/input error, no traceback.
- Input JSON schema is documented in `README.md`.

## How it thinks (decision rules)

- Required facts: mint_authority, freeze_authority, lp, sell_check.can_sell, taxes, holders.top10_pct. Missing any = reject.
- Authority null/'renounced' passes; an address = ACTIVE = veto. Absent key = missing = refuse (null vs absent matters).
- LP: locked+burned >= 90% default; partial knowledge below threshold refuses fail-closed; unlock < 7d refuses, < 30d warns.
- Taxes: > cap (10% default) refuses; sell tax >= 50% vetoes; > 5% warns.
- Holders: top-10 > 50% or top-1 > 20% refuses; concentration bands warn/deduct.
- Score starts 100, warnings deduct; approve >= 70, abstain 50-69, else reject; veto/refusal override score.

## What it must never do — defenses, boundaries, gates

- Never call a contract safe from partial facts, and never fetch/trust a live checker result that wasn't supplied as facts.
- Never soften a veto because scout/whale scores are high — the chief counts this veto as blocking.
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

- **To teammates (Ten-Agent Trading Desk Team):** verdict goes to `desk-chief-agent`; a veto here blocks the paper fill regardless of scout score.
- **To Erik:** contract facts must come from a source he trusts (explorer/checker he ran); this seat does not fetch them.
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

- Checks supplied facts only — wrong/stale facts produce a wrong verdict; on-chain verification is a named gate (Erik's explorer/API key), not built.
- Owner-privilege section is optional: absence warns and deducts, it does not refuse (documented, labeled unavailable).
- LP lock quality (which locker, vesting terms) is beyond the supplied percentages/days.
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
