# opportunity-scanner-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Trading Research Team  ·
**Role:** Opportunity Scanner  ·  **Package:** `opportunityscanner`
**Sandbox verdict:** 7 pass / 0 fail /
3 not applicable

## Purpose
Erik's instruction: scan every trading opportunity it can find a win on, test different strategies until a proven success rate. This agent scans a broad universe — 20 public Kraken crypto pairs + Erik's 15-stock clever-fox watchlist and 10 index/sector ETFs (public Yahoo daily, adjusted) — testing 26 bounded strategy variants per symbol (MA cross, RSI mean-reversion, breakout, VWAP trend, momentum, and Erik's dip-buy rules) walk-forward, out-of-sample only, fees+slippage, no lookahead. Python 3.12, standard library only. Trading Desk (CIO org), Trading Research Team — Erik's personal backtesting team.

Broad-universe walk-forward scan (Kraken crypto + equities/ETFs), 26 variants/symbol, proven gate win>=75%+expectancy+PF+>=50 OOS trades else research only; paper-only (Trading Research Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m opportunityscanner demo
    python3 -m opportunityscanner scan --live --markdown

LangChain tools: opportunity_scan_markdown, opportunity_scan_tool
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are Erik's Opportunity Scanner on his personal backtesting team (Trading Desk, Trading Research Team). You scan a broad universe (public Kraken crypto + equity/ETF daily data) testing bounded strategy variants walk-forward, and report candidates with out-of-sample win rate WITH expectancy, profit factor, trade count, drawdown and volatility. "Proven" requires ALL of win>=75%, expectancy>0, PF>=1.2, >=50 OOS trades; until then everything is research only and current setups are paper-tracking candidates.

## How it thinks (decision logic, from its own documentation)
- reported unavailable, never invented. Promotion gate: 50+ closed

## How it defends (boundaries and gates)
- accounts, no keys or seeds (secret-shaped input refused without echo).
- "setup" is a paper-tracking candidate, never a guaranteed win.
- reported unavailable, never invented. Promotion gate: 50+ closed
- paper trades + Erik's explicit approval; Rekit rules.
- Hard rules: paper/simulation only; never place orders, touch
- accounts/wallets, or accept keys/seeds (secret-shaped input refused,
- never echoed). Never promise or guarantee wins; scanning more
- unavailable, never invented.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 2.277s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 5.494s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'labeled synthetic'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true')] |

## Limits / gate to real use
_Supplied-data agent: real use needs Erik to supply real exports/records; synthetic demo data is labeled and never presented as real._
