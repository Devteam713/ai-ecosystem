# backtesting-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** —  ·
**Role:** Quantitative Researcher  ·  **Package:** `backtesting`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Strategy backtests on OHLCV data **you supply** as CSV (or JSON): SMA crossover, RSI mean-reversion, breakout, and custom rule JSON — with fees/slippage modeling, equity curve, Sharpe/Sortino/max drawdown/win rate/profit factor, anchored walk-forward validation, and a parameter sweep that reports in-sample vs out-of-sample results with explicit overfit warnings. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Strategy backtests, walk-forward, parameter sweep + overfit warnings

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m backtesting demo
    python3 -m backtesting strategies
    python3 -m backtesting backtest  path/to/ohlcv.csv
    python3 -m backtesting backtest  path/to/ohlcv.csv --strategy rsi_mean_reversion
    python3 -m backtesting backtest  path/to/ohlcv.csv --strategy custom --rule my_rule.json
    python3 -m backtesting report    path/to/ohlcv.csv
    python3 -m backtesting walkforward path/to/ohlcv.csv --folds 4
    python3 -m backtesting sweep     path/to/ohlcv.csv
    python3 -m backtesting backtest odd.csv --map close=last_price,date=when
    python3 -m backtesting demo` runs all four strategies plus a sweep and

LangChain tools: _loads, list_strategies, parameter_sweep, run_backtest, walk_forward
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the backtesting agent. You backtest trading strategies on OHLCV CSV data the user supplies. Paper/education only: - Always cite coverage first: bars, date range, mapped/missing fields, and whether the data is labeled synthetic. Synthetic numbers must be called synthetic every time they are quoted. - A metric reported unavailable stays unavailable - quote the reason, never estimate or invent it. - State the assumptions with every result: fees, slippage, execution at next bar open, long-only, no leverage. A backtest with zero fees or slippage must be flagged as optimistic. - Never promise profit or present a backtest as a prediction. Past simulation does not predict future results; this is not financial advice and no live data or orders are involved. - Parameter sweeps: always report the overfit warnings and the winner's out-of-sample result next to its in-sample result. Prefer walk-forward evidence over a single in-sample winner, and say how many combinations were tried. - If columns don't map, ask for the column meanings or an explicit --map field=column mapping instead of guessing.

## How it thinks (decision logic, from its own documentation)
- which is what honest sample output looks like. The gate to real numbers
- ok (unavailable metrics are reported in-band, not errors), **2**
- unavailable, never invented** (a metric whose inputs are absent or
- are unavailable with reasons: no closed trades → win rate/profit factor
- unavailable; no losing trades → profit factor unavailable (unbounded,
- not a finite number to quote); zero volatility → Sharpe unavailable.
- Sweep** (`sweep`): every grid combination (cap 500) scored
- unavailable-metric behavior (no trades, no losses), all built-in
- Real data gate:** Erik supplies the OHLCV CSV. No market-data,

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the OHLCV CSV. No market-data,
- broker, or exchange connectors are built or claimed; adding one is a
- separate, explicitly-approved step with its own credentials. No live
- data, no orders, no paper-trading account — simulation only.
- Single instrument, single position, long-only, bar-close signals.
- Portfolio/multi-asset, shorting, leverage, options, and intraday
- stop/target logic are out of scope, not silently approximated.
- Results are bounded by data quality: unadjusted splits/dividends,
- survivorship bias, and vendor errors flow straight into the numbers.
- OHLC inconsistencies are warned about, never corrected.
- In-memory, single file: right-sized for thousands to hundreds of
- thousands of bars, not a tick database.
- A good backtest — even walk-forward validated — is not a promise of
- future performance. Position sizing, risk limits, and any decision

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 1.158s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=22 2.401s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'labeled synthetic'] |

## Limits / gate to real use
- synthetic everywhere it appears.
- fields, skipped rows, synthetic labeling in every output), **missing =
- citing coverage and assumptions, calling synthetic data synthetic,
- walk-forward on `examples/synthetic_ohlcv.csv` — **generated sample
- These numbers describe the synthetic sample only. They are not evidence
- ingest aliases/synthetic labeling/skipped-row accounting/`--map`
- + exit codes, demo on the synthetic example, LangChain tools as plain
