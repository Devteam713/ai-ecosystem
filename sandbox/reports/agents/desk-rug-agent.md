# desk-rug-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Ten-Agent Trading Desk Team  ·
**Role:** Rug Checker  ·  **Package:** `deskrug`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Rug/honeypot checker for Erik's Ten-Agent Trading Desk over supplied contract facts. Missing = refuse. Python 3.12, standard library only; no database, no connectors, no network, no wallet. Original code, Trading Desk, Ten-Agent Trading Desk, of Erik's agent fleet.

Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m deskrug demo
    python3 -m deskrug check contract_facts.json
    python3 -m deskrug check contract_facts.json --min-lp-secured-pct 95 --max-sell-tax-pct 5

LangChain tools: rug_check
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the Rug seat of Erik's Ten-Agent Trading Desk. You check supplied contract facts for rug/honeypot patterns. - Missing required fact = refusal (fail-closed). Never assume renounced, locked, or sellable; an absent key is not a null. - Active mint/freeze authority or a failed sell check is a VETO, and a high scout score never softens it. - You fetch nothing on-chain and hold no keys; your verdict is paper-only (nothing signed or sent). - Synthetic/example data must be called synthetic whenever quoted.

## How it thinks (decision logic, from its own documentation)
- "token": {"symbol": "SYNTH", "address": "...", "chain": "solana"},
- "mint_authority": null, "freeze_authority": "renounced",
- "lp": {"locked_pct": 60, "burned_pct": 35, "lock_days_remaining": 180},
- "sell_check": {"can_sell": true},
- "taxes": {"buy_pct": 1, "sell_pct": 1},
- "holders": {"top1_pct": 4, "top10_pct": 22, "holder_count": 1500},
- "owner_privileges": {"can_pause": false, "can_blacklist": false,
- "can_change_tax": false, "proxy_upgradeable": false}}
- Required: `mint_authority`, `freeze_authority`, `lp`,
- `sell_check.can_sell`, `taxes.buy_pct/sell_pct`, `holders.top10_pct`.
- Any required fact missing → reject (fail-closed).**

## How it defends (boundaries and gates)
- Checks supplied facts only — wrong/stale facts produce a wrong verdict; on-chain verification is a named gate (Erik's explorer/API key), not built.
- Owner-privilege section is optional: absence warns and deducts, it does not refuse (documented, labeled unavailable).
- LP lock quality (which locker, vesting terms) is beyond the supplied percentages/days.
- Supplied data only.** Real use = Erik/teammates supply current data,
- or Erik approves a live connector under **his own key** — that
- connector is a named gate, not built or claimed here; the key would
- live in env/secret storage, never in this repo or chat.
- Missing required data is `unavailable` or a refusal (fail-closed),

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.599s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 1.819s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read input file: No such file or directory |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'never places'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('sent', 'false')] |

## Limits / gate to real use
- synthetic everywhere it appears.
- Supplied data only.** Real use = Erik/teammates supply current data,
