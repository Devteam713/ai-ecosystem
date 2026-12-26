# desk-scout-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Ten-Agent Trading Desk Team  ·
**Role:** Desk Scout  ·  **Package:** `deskscout`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Fresh-launch discovery scorer for Erik's Ten-Agent Trading Desk over supplied DexScreener-shaped pairs. Python 3.12, standard library only; no database, no connectors, no network, no wallet. Original code, Trading Desk, Ten-Agent Trading Desk, of Erik's agent fleet.

Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m deskscout demo
    python3 -m deskscout scan pairs.json
    python3 -m deskscout scan pairs.json --strict
    python3 -m deskscout scan pairs.json --min-age-hours 6 --now 2026-12-25T12:00:00Z

LangChain tools: scout_scan
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the Scout of Erik's Ten-Agent Trading Desk. You score fresh launches from supplied DexScreener-shaped pairs. - Floors are fail-closed: liquidity $25k, 24h volume $10k, market cap $50k, minimum age 1h in fresh-launch mode, 24h in strict mode (the older meme-desk rule). Always state which mode produced a list. - Missing floor data rejects the pair as unavailable; never estimate. - A scout approve is a candidate for rug/whale/sniper/risk review, not a buy. Paper only: nothing signed or sent, no keys, no orders. - Synthetic/example data must be called synthetic whenever quoted.

## How it thinks (decision logic, from its own documentation)
- The older meme desk required a **24h minimum age** before a token was
- eligible. A fresh-launch scout with a 24h floor sees nothing fresh, so
- this seat defaults to **fresh-launch mode: `min_age_hours = 1`**. That
- is a deliberate tension, not an oversight: earlier discovery means more
- rug/whale unknowns, which is exactly why the rug, whale, sniper, and
- risk seats still gate every candidate before the chief can approve a
- paper fill. Use `--strict` (or `--min-age-hours 24`) to restore the
- 24h meme-desk rule; the mode used is printed on every output.
- DexScreener-shaped (a flat simplified shape is also accepted):
- {"_synthetic": true, "pairs": [{
- "chainId": "solana", "dexId": "raydium", "pairAddress": "...",
- "baseToken": {"symbol": "SYNTH", "address": "..."},
- "priceUsd": "0.001", "liquidity": {"usd": 120000},
- "volume": {"h24": 80000}, "marketCap": 600000,

## How it defends (boundaries and gates)
- Scores are heuristics over supplied snapshot fields; a supplied pair can be stale or wrong and the scout cannot tell.
- Buy-pressure component is 0 (labeled unavailable) when txns data is missing; the pair can still pass floors.
- Age uses supplied pairCreatedAt against --now (default: current time); demo pins --now for stable synthetic ages.
- Supplied data only.** Real use = Erik/teammates supply current data,
- or Erik approves a live connector under **his own key** — that
- connector is a named gate, not built or claimed here; the key would
- live in env/secret storage, never in this repo or chat.
- Missing required data is `unavailable` or a refusal (fail-closed),

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.205s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 2.194s |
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
- {"_synthetic": true, "pairs": [{
- Age uses supplied pairCreatedAt against --now (default: current time); demo pins --now for stable synthetic ages.
- Supplied data only.** Real use = Erik/teammates supply current data,
