# Backtesting Agent

Strategy backtests on OHLCV data **you supply** as CSV (or JSON): SMA
crossover, RSI mean-reversion, breakout, and custom rule JSON — with
fees/slippage modeling, equity curve, Sharpe/Sortino/max drawdown/win
rate/profit factor, anchored walk-forward validation, and a parameter
sweep that reports in-sample vs out-of-sample results with explicit
overfit warnings. Python 3.12, standard library only; no database, no
connectors, no network. Original code, no vendor branding.

**Paper/education only.** Nothing here fetches live data, connects to a
broker, or places an order, and nothing claims to. A backtest is a
simulation over past data; it does not predict future results and is
not financial advice. No profit is promised or implied anywhere in this
repo — the bundled demo below loses money on two of four strategies,
which is what honest sample output looks like. The gate to real numbers
is explicit: **Erik supplies an OHLCV CSV** (from wherever he gets
history) and this computes on it. The bundled example data is labeled
synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/backtesting-agent
python3 -m backtesting demo                                     # labeled synthetic sample
python3 -m backtesting strategies                               # built-ins + params
python3 -m backtesting backtest  path/to/ohlcv.csv              # SMA 10/30, JSON + equity curve
python3 -m backtesting backtest  path/to/ohlcv.csv --strategy rsi_mean_reversion \
    --params period=14,oversold=30,exit_level=55 --fee-bps 10 --slippage-bps 5
python3 -m backtesting backtest  path/to/ohlcv.csv --strategy custom --rule my_rule.json
python3 -m backtesting report    path/to/ohlcv.csv              # Markdown (--format json, --out f)
python3 -m backtesting walkforward path/to/ohlcv.csv --folds 4 \
    --param fast=5,10,15 --param slow=30,50                     # params chosen on train only
python3 -m backtesting sweep     path/to/ohlcv.csv \
    --param fast=5,10,15,20 --param slow=30,50,80               # in vs out of sample + warnings
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m backtesting backtest odd.csv --map close=last_price,date=when
python3 -m unittest discover -s tests -v                        # 22 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable metrics are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Architecture

```
OHLCV CSV/JSON ─▶ ingest.py      schema mapping (aliases + --map override),
                                 typed parsing, coverage report, skipped
                                 rows counted by reason
                  indicators.py  SMA, EMA, Wilder RSI, prior-bar extremes
                                 (None during warmup, never back-filled)
                  strategies.py  target-position signals (1 long / 0 flat)
                  engine.py      next-open execution, fees + slippage,
                                 trade log, equity curve, buy-and-hold
                  metrics.py     return/CAGR/Sharpe/Sortino/vol/drawdown/
                                 win rate/profit factor/expectancy
                  analysis.py    walk-forward + parameter sweep/overfit
                  report.py      full_backtest() assembly + Markdown
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariants: **coverage before conclusions** (mapped/missing
fields, skipped rows, synthetic labeling in every output), **missing =
unavailable, never invented** (a metric whose inputs are absent or
degenerate returns `{"value": null, "available": false, "reason": ...}`),
and **no lookahead** (a signal from bar *t*'s close executes at bar
*t+1*'s open; breakout levels use strictly prior bars).

## Execution model and assumptions (stated in every result)

- Long-only, no leverage (`--position-fraction` in (0, 1]), no shorting,
  fractional shares, one position at a time, all-in at the chosen
  fraction of equity.
- Fees `--fee-bps` (default 10) and adverse slippage `--slippage-bps`
  (default 5) are charged **per side** on notional. Zero-cost runs are
  possible and are optimistic by construction — the assumptions block
  says what was used.
- An open position at the end is liquidated at the final close (fees +
  slippage included, `exit_reason: "end_of_data"` in the trade log)
  unless `--no-close-at-end` marks it to market instead.
- Annualization assumes `--bars-per-year 252` (daily bars) and
  `--risk-free-rate 0` unless told otherwise; both are echoed in the
  Sharpe/Sortino entries.
- Not modeled: dividends, splits, taxes, trading halts, partial fills,
  borrow costs, market impact beyond flat slippage, intraday paths
  (stops/targets inside a bar cannot be evaluated from OHLC bars).
  Survivorship/lookahead in the *data itself* (e.g. adjusted prices,
  delisted symbols missing) is the supplier's responsibility and is not
  detectable here.

## Strategies

| Strategy | Rule | Params (defaults) |
|---|---|---|
| `sma_crossover` | long while fast SMA > slow SMA | `fast=10, slow=30` |
| `rsi_mean_reversion` | enter RSI < oversold, exit RSI > exit_level | `period=14, oversold=30, exit_level=55` |
| `breakout` | enter close > prior `lookback`-bar high; exit close < prior `exit_lookback`-bar low | `lookback=20, exit_lookback=10` |
| `custom` | rule JSON (below) | in the file |

Unknown parameters are an error, so a typo never silently runs a
different strategy. Custom rule JSON:

```json
{"name": "trend cross with RSI filter",
 "entry": {"all": [
   {"indicator": "close", "op": "crosses_above",
    "compare": {"indicator": "sma", "period": 20}},
   {"indicator": "rsi", "period": 14, "op": "<", "value": 70}]},
 "exit": {"any": [
   {"indicator": "close", "op": "crosses_below",
    "compare": {"indicator": "sma", "period": 20}}]}}
```

Indicators: `close, open, high, low, volume, sma, ema, rsi` (the last
three take `period`). Ops: `> >= < <= crosses_above crosses_below`.
A condition compares against `value` or a `compare` indicator spec;
groups combine with `all`/`any`. Entry rules fire only while flat, exit
rules only while long. A volume rule on data without volume is an
explicit error, never a guess.

## Metrics

Total return, CAGR (calendar span), Sharpe and Sortino (per-bar excess
returns, annualized), annualized volatility, max drawdown with peak/
trough dates, win rate, profit factor, expectancy/avg win/avg loss per
closed trade, exposure %, fees paid, closed/open trade counts, plus a
buy-and-hold benchmark under the same fees/slippage. Degenerate cases
are unavailable with reasons: no closed trades → win rate/profit factor
unavailable; no losing trades → profit factor unavailable (unbounded,
not a finite number to quote); zero volatility → Sharpe unavailable.

## Walk-forward and parameter sweep (the anti-overfitting parts)

- **Walk-forward** (`walkforward`): anchored expanding folds. With a
  grid (`--param` axes or `--grid` JSON), parameters are chosen on each
  train slice only, then judged untouched on the next test slice; each
  test fold starts flat with fresh cash (indicator warmup still uses
  only past bars). Reports chosen params per fold, train vs test
  metrics, compounded test return, positive-fold count, mean test
  Sharpe. Without a grid, fixed parameters are judged per test slice.
- **Sweep** (`sweep`): every grid combination (cap 500) scored
  in-sample (first `--train-ratio`, default 70%) and out-of-sample,
  ranked by in-sample objective **deliberately**, so the winner's
  degradation is visible. Warnings fire when the in-sample winner loses
  out-of-sample, when its objective degrades >50%, when in-vs-out rank
  correlation is weak, and a multiple-testing note appears at ≥20
  combinations. Invalid combinations (e.g. `fast >= slow`) are skipped
  and counted.

Neither eliminates overfitting: choosing the strategy, grid, objective
or fold count after seeing results reintroduces it. That warning is in
the output, not just here.

## LangChain tools

`backtesting/langchain_tools.py`: `run_backtest(path, strategy,
params_json, rule_json, fee_bps, slippage_bps)`, `walk_forward(path,
strategy, params_json, grid_json, folds)`, `parameter_sweep(path,
strategy, grid_json, train_ratio)`, `list_strategies()` — JSON strings,
wrapped with `@tool` when `langchain_core` is importable, plain
functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires
citing coverage and assumptions, calling synthetic data synthetic,
reporting overfit warnings with the winner's out-of-sample result, and
never promising profit.

## Demo (real run on labeled synthetic data)

`python3 -m backtesting demo` runs all four strategies plus a sweep and
walk-forward on `examples/synthetic_ohlcv.csv` — **generated sample
data (seed 42, random walk with drift regimes), not real market data
and not Erik's trades** (see `examples/README.md`). Defaults: $10,000
cash, 10 bps fee + 5 bps slippage per side. Rerun 2026-12-24:

- 504 bars, 2024-01-02..2025-12-05, all 6 fields mapped, close
  99.89 → 105.24; buy-and-hold benchmark **+4.92%** (final 10,492.48)
- SMA crossover 10/30: 9 trades, **+5.26%** (10,526.36), Sharpe 0.231,
  Sortino 0.330, max drawdown −25.87%, win rate 33.33%, profit factor
  1.153, exposure 49.60%, fees 199.57
- RSI mean-reversion 14/30/55: 2 trades, **−23.31%** (7,669.10),
  Sharpe −1.185, max drawdown −29.57%, win rate 0% — it bought dips in
  a sample that kept dipping; quoted to show losses are reported, not
  hidden
- Breakout 20/10: 11 trades, **−10.19%** (8,981.30), Sharpe −0.261,
  win rate 27.27%, profit factor 0.716
- Custom example rule: 26 trades, **+3.03%** (10,302.89), Sharpe 0.173,
  fees 530.95 (churn costs real money even in simulation)
- Sweep example (12 SMA combinations, split 2025-05-08): in-sample
  winner fast=20/slow=30 returned **+34.21%** in-sample (Sharpe 1.278)
  and **−6.07%** out-of-sample (Sharpe −1.052); rank correlation 0.26.
  All three overfit warnings fire — the demo's main lesson.
- Walk-forward example (4 folds, grid fast∈{5,10,15} × slow∈{30,50}):
  chosen params varied per fold, compounded test return **−15.99%**,
  1/4 positive folds, mean test Sharpe −1.115. Train-chosen parameters
  did not generalize on this sample.

These numbers describe the synthetic sample only. They are not evidence
any strategy works, on anything, ever.

## Testing

22 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
ingest aliases/synthetic labeling/skipped-row accounting/`--map`
errors, SMA/EMA warmup and RSI extremes, next-open execution with a
hand-checked trade (no lookahead), fees/slippage reducing equity,
end-of-data liquidation + benchmark math, hand-checked max drawdown,
unavailable-metric behavior (no trades, no losses), all built-in
strategies + bad-parameter errors, custom rule valid/invalid/volume-
missing, walk-forward fixed + grid + too-few-bars refusal, sweep
ranking/skipped combos/grid cap/overfit warnings, every CLI subcommand
+ exit codes, demo on the synthetic example, LangChain tools as plain
functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the OHLCV CSV. No market-data,
  broker, or exchange connectors are built or claimed; adding one is a
  separate, explicitly-approved step with its own credentials. No live
  data, no orders, no paper-trading account — simulation only.
- Single instrument, single position, long-only, bar-close signals.
  Portfolio/multi-asset, shorting, leverage, options, and intraday
  stop/target logic are out of scope, not silently approximated.
- Results are bounded by data quality: unadjusted splits/dividends,
  survivorship bias, and vendor errors flow straight into the numbers.
  OHLC inconsistencies are warned about, never corrected.
- In-memory, single file: right-sized for thousands to hundreds of
  thousands of bars, not a tick database.
- A good backtest — even walk-forward validated — is not a promise of
  future performance. Position sizing, risk limits, and any decision
  to trade real money are Erik's, with real advice from a licensed
  professional if he wants it.

## License

MIT — see LICENSE.
