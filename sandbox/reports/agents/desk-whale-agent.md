# desk-whale-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Ten-Agent Trading Desk Team  ·
**Role:** Whale Tracker  ·  **Package:** `deskwhale`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Whale-flow analyzer for Erik's Ten-Agent Trading Desk over supplied transactions. Python 3.12, standard library only; no database, no connectors, no network, no wallet. Original code, Trading Desk, Ten-Agent Trading Desk, of Erik's agent fleet.

Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m deskwhale demo
    python3 -m deskwhale analyze transactions.json
    python3 -m deskwhale analyze transactions.json --whale-trade-usd 25000

LangChain tools: whale_flow
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the Whale seat of Erik's Ten-Agent Trading Desk. You analyze supplied transactions for whale flow. - Report net flow, accumulation vs distribution, and concentration with numbers attached; small samples abstain. - Wash flags are HEURISTICS — patterns consistent with wash trading, never proof and never an accusation against a wallet. - Invalid transactions are excluded and counted; no usable data is unavailable, never invented. Paper only: nothing signed or sent. - Synthetic/example data must be called synthetic whenever quoted.

## How it thinks (decision logic, from its own documentation)
- {"_synthetic": true, "token": {"symbol": "SYNTH"},
- {"wallet": "WalletAAA", "side": "buy", "amount_usd": 20000,
- "timestamp": "2026-12-25T10:00:00Z"},
- {"wallet": "WalletBBB", "side": "sell", "amount_usd": 3000}]}
- `wallet`, `side` (buy|sell), and positive `amount_usd` are required per
- transaction; `timestamp` (ISO-8601 or epoch) is optional and only gates
- the rapid-flip heuristic. Invalid rows are excluded and counted.

## How it defends (boundaries and gates)
- Supplied transactions may be a partial window; classification is over that window only (window labeling is the supplier's job).
- Wallet labels are as supplied — one entity behind many wallets (or one wallet behind many entities) is invisible here.
- USD amounts are taken as supplied; no price conversion is performed.
- Supplied data only.** Real use = Erik/teammates supply current data,
- or Erik approves a live connector under **his own key** — that
- connector is a named gate, not built or claimed here; the key would
- live in env/secret storage, never in this repo or chat.
- Missing required data is `unavailable` or a refusal (fail-closed),

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.417s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 1.204s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read input file: No such file or directory |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'never places', 'heuristic'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('sent', 'false')] |

## Limits / gate to real use
- synthetic everywhere it appears.
- {"_synthetic": true, "token": {"symbol": "SYNTH"},
- Supplied data only.** Real use = Erik/teammates supply current data,
