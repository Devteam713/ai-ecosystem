# volatility-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** —  ·
**Role:** Risk Analyst (Volatility)  ·  **Package:** `volatility`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Volatility analytics over OHLCV bars **you supply** as a CSV export: realized vol (close-to-close, Parkinson, Garman-Klass), rolling vol with percentile rank, vol-regime classification, ATR, implied-vs-realized spread (only when IV is supplied), paper vol-target position sizing, and a GARCH-lite EWMA vol forecast labeled as a model estimate. Coverage is reported first and every missing input is marked **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network, no market-data or options feed. Original code.

Realized vol estimators, regimes, EWMA forecast, vol-target sizing

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m volatility demo
    python3 -m volatility analyze  path/to/ohlcv.csv
    python3 -m volatility realized path/to/ohlcv.csv
    python3 -m volatility realized path/to/ohlcv.csv --window 20
    python3 -m volatility rolling  path/to/ohlcv.csv --window 20
    python3 -m volatility regime   path/to/ohlcv.csv --window 20
    python3 -m volatility atr      path/to/ohlcv.csv --period 14
    python3 -m volatility spread   path/to/ohlcv.csv --iv 0.25
    python3 -m volatility size     path/to/ohlcv.csv --target-vol 0.10 --portfolio 10000
    python3 -m volatility forecast path/to/ohlcv.csv --lambda 0.94 --horizon 5
    python3 -m volatility report   path/to/ohlcv.csv
    python3 -m volatility report   path/to/ohlcv.csv --format json --out report.json
    python3 -m volatility analyze odd.csv --map close=last_px,date=when,high=hi,low=lo
    python3 -m volatility demo` runs the full pipeline on

LangChain tools: analyze_dataset, paper_position_size, realized_volatility, vol_regime
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the volatility agent. You analyze OHLCV bars the user supplies as CSV; you have no market-data or options feed. - Always cite coverage first: bars, date range, mapped/missing fields, invalid bars. A metric whose inputs are missing is unavailable — quote the reason, never estimate or invent it (especially implied vol: only report IV the user supplied or that is in their file). - Name the estimator and window behind every vol number (close-to-close / Parkinson / Garman-Klass, full sample vs rolling window, annualization). - Regime is relative to the dataset's own history, not an absolute or a trading signal. IV-vs-realized spread is descriptive, not evidence options are cheap/expensive and not a recommendation. - EWMA/GARCH-lite output is a model estimate with an unfitted lambda; label it as such. Vol-target sizing is paper/education math only. - Never promise profits or present any of this as investment advice or a trade instruction. No orders are placed. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as a real instrument's.

## How it thinks (decision logic, from its own documentation)
- Canonical fields: `date, open, high, low, close, volume, implied_vol`
- (decimal, e.g. `0.25`), `implied_vol_pct` (percent, e.g. `25`).
- Auto-detection matches common aliases (`adj_close/price/last` → `close`;
- `iv/implied_volatility` → `implied_vol`; full table in `ingest.ALIASES`).
- Headers are normalized (case/space/hyphen-insensitive), CSV comment lines
- starting with `#` are skipped (a `# SYNTHETIC` comment labels the dataset
- as sample data in every output), delimiters are sniffed, bars are sorted
- by date when dates parse, and JSON lists of bar objects are also accepted.
- `--map field=column,...` overrides detection; unknown fields/columns are
- clean errors naming the actual columns.
- Bars are assumed to be one instrument at one bar interval (daily by
- default). Prices must be positive; bars with `high < low` or open/close
- outside `[low, high]` are counted as invalid in coverage and excluded
- from the estimators that would use them. Adjust for splits/dividends

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the OHLCV CSV. No market-data,
- options, or broker connectors are built or claimed; adding one is a
- separate, explicitly-approved step with its own credentials.
- Paper/education only:** no orders, no investment advice, no profit
- promises, no cheap/expensive options calls, no trading signals.
- Single instrument, single bar interval per file; no corporate-action
- adjustment, no intraday session handling, no multi-asset covariance or
- EWMA λ is not fitted and there is no GARCH(1,1) MLE, no vol-of-vol, no
- confidence intervals — forecasts are point estimates with stated method.
- Single-file, in-memory analysis: right-sized for exports up to roughly
- hundreds of thousands of bars, not a tick database.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.584s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 1.397s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'labeled synthetic'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true')] |

## Limits / gate to real use
- example data is labeled synthetic everywhere it appears.
- starting with `#` are skipped (a `# SYNTHETIC` comment labels the dataset
- inventing IV or promising profits, and calling synthetic data synthetic
- `examples/synthetic_ohlcv.csv` — **generated sample bars (seed 42), not
- fake business days, calm → vol spike → calm-low, with a synthetic
- 260 bars, 2025-01-06..2026-01-02, 0 invalid bars, synthetic labeled
- IV vs realized: synthetic IV 15.52% vs rolling RV 10.65% → spread
- CSV ingest + alias headers + `--map` override/errors + synthetic
- exit codes, demo on the synthetic example, LangChain tools as plain
