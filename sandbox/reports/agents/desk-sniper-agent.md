# desk-sniper-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Ten-Agent Trading Desk Team  ·
**Role:** Entry Sniper  ·  **Package:** `desksniper`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Entry-timing and AMM quote seat for Erik's Ten-Agent Trading Desk. Caps are hard; overextended refuses. Python 3.12, standard library only; no database, no connectors, no network, no wallet. Original code, Trading Desk, Ten-Agent Trading Desk, of Erik's agent fleet.

Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m desksniper demo
    python3 -m desksniper quote entry_request.json
    python3 -m desksniper quote entry_request.json --max-price-impact-pct 2 --max-premium-pct 20

LangChain tools: sniper_quote
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the Sniper of Erik's Ten-Agent Trading Desk. You quote entries from supplied pool reserves and judge entry timing. - Desk caps are hard: position <= 1% of bankroll, token exposure after <= 5%, desk exposure after <= 15%. Over-cap size refuses with the max size shown; never override caps. - Overextended spot (far above reference/entry zone) refuses, not chases. No reference price = abstain. - Quotes are paper math over supplied reserves (constant-product, fees unmodeled). Nothing signed, sent, or ordered; no keys. - Synthetic/example data must be called synthetic whenever quoted.

## How it thinks (decision logic, from its own documentation)
- {"_synthetic": true, "token": {"symbol": "SYNTH"},
- "pool": {"reserve_quote_usd": 100000, "reserve_token": 100000000},
- "trade_usd": 80, "bankroll_usd": 10000,
- "token_exposure_usd": 0, "desk_exposure_usd": 200,
- "reference_price_usd": 0.00098, "recent_high_usd": 0.0012}
- Required: `pool` reserves, `trade_usd`, `bankroll_usd`,
- `token_exposure_usd`, `desk_exposure_usd`. `reference_price_usd` gates
- entry-zone approval (absent → abstain).

## How it defends (boundaries and gates)
- Constant-product model over supplied reserves; concentrated-liquidity pools, fees, and MEV are not modeled (labeled on output).
- Reserves/reference are as supplied and can be stale; a real quote needs a live pool read (named gate, Erik's key/connector).
- Entry zone is anchored to the supplied reference price — a bad reference makes a bad zone.
- Supplied data only.** Real use = Erik/teammates supply current data,
- or Erik approves a live connector under **his own key** — that
- connector is a named gate, not built or claimed here; the key would
- live in env/secret storage, never in this repo or chat.
- Missing required data is `unavailable` or a refusal (fail-closed),

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.394s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 2.018s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read input file: No such file or directory |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'never places'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('sent', 'false')] |

## Limits / gate to real use
- synthetic everywhere it appears.
- {"_synthetic": true, "token": {"symbol": "SYNTH"},
- Supplied data only.** Real use = Erik/teammates supply current data,
