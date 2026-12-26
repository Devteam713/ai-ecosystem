# Desk Rug Agent

Rug/honeypot checker for Erik's Ten-Agent Trading Desk over supplied contract facts. Missing = refuse.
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

- **Vetoes** — active mint/freeze authority, cannot-sell, sell tax >= 50%.
- **LP lock/burn** — >= 90% secured default, imminent-unlock refusal, partial-knowledge fail-closed.
- **Tax + holder caps** — configurable, with warning bands and score deductions.
- **Missing = refuse** — absent authority key is not renounced; unknown LP is not locked.

## Quick start

```bash
cd ~/workspace/desk-rug-agent
python3 -m deskrug demo
python3 -m deskrug check contract_facts.json
python3 -m deskrug check contract_facts.json --min-lp-secured-pct 95 --max-sell-tax-pct 5
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
reported in-band), **2** usage/input error (no traceback; secret-shaped
input refused without echo).

## Input schema (supplied data)

```json
{"_synthetic": true,
 "token": {"symbol": "SYNTH", "address": "...", "chain": "solana"},
 "mint_authority": null, "freeze_authority": "renounced",
 "lp": {"locked_pct": 60, "burned_pct": 35, "lock_days_remaining": 180},
 "sell_check": {"can_sell": true},
 "taxes": {"buy_pct": 1, "sell_pct": 1},
 "holders": {"top1_pct": 4, "top10_pct": 22, "holder_count": 1500},
 "owner_privileges": {"can_pause": false, "can_blacklist": false,
                      "can_change_tax": false, "proxy_upgradeable": false}}
```

Required: `mint_authority`, `freeze_authority`, `lp`,
`sell_check.can_sell`, `taxes.buy_pct/sell_pct`, `holders.top10_pct`.
**Any required fact missing → reject (fail-closed).**

## Architecture

```
core.py         authority/LP/sell-check/tax/holder rules,
                veto vs refuse vs warn, scoring
common.py       secret refusal, validation, paper-only envelope
cli.py          argparse subcommands, exit-code contract
langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Checks supplied facts only — wrong/stale facts produce a wrong verdict; on-chain verification is a named gate (Erik's explorer/API key), not built.
- Owner-privilege section is optional: absence warns and deducts, it does not refuse (documented, labeled unavailable).
- LP lock quality (which locker, vesting terms) is beyond the supplied percentages/days.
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
