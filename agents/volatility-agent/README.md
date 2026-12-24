# Volatility Agent

Volatility analytics over OHLCV bars **you supply** as a CSV export:
realized vol (close-to-close, Parkinson, Garman-Klass), rolling vol with
percentile rank, vol-regime classification, ATR, implied-vs-realized
spread (only when IV is supplied), paper vol-target position sizing, and
a GARCH-lite EWMA vol forecast labeled as a model estimate. Coverage is
reported first and every missing input is marked **unavailable**, never
invented. Python 3.12, standard library only; no database, no connectors,
no network, no market-data or options feed. Original code.

**Paper/education only.** Nothing here places orders, connects to a
broker, gives investment advice, or promises profits. The gate to real
numbers is explicit: **Erik supplies an OHLCV CSV** (from a broker/data
export, a spreadsheet, wherever) and this computes on it. The bundled
example data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/volatility-agent
python3 -m volatility demo                                   # labeled synthetic sample
python3 -m volatility analyze  path/to/ohlcv.csv             # everything, JSON
python3 -m volatility realized path/to/ohlcv.csv             # 3 estimators, full sample
python3 -m volatility realized path/to/ohlcv.csv --window 20 # last 20 returns/bars
python3 -m volatility rolling  path/to/ohlcv.csv --window 20 # + percentile rank
python3 -m volatility regime   path/to/ohlcv.csv --window 20
python3 -m volatility atr      path/to/ohlcv.csv --period 14
python3 -m volatility spread   path/to/ohlcv.csv --iv 0.25   # or --iv-pct 25
python3 -m volatility size     path/to/ohlcv.csv --target-vol 0.10 --portfolio 10000
python3 -m volatility forecast path/to/ohlcv.csv --lambda 0.94 --horizon 5
python3 -m volatility report   path/to/ohlcv.csv             # Markdown
python3 -m volatility report   path/to/ohlcv.csv --format json --out report.json
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m volatility analyze odd.csv --map close=last_px,date=when,high=hi,low=lo
# Calendar/crypto bars: --periods-per-year 365 (default 252 trading days)
python3 -m unittest discover -s tests -v                     # 14 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable metrics are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr.

## Architecture

```
OHLCV CSV ─▶ ingest.py      schema mapping (aliases + --map override),
                            typed parsing, coverage, invalid-bar count
             ├─ realized.py   close-to-close / Parkinson / Garman-Klass,
             │                rolling vol + percentile rank
             ├─ indicators.py regime bands, Wilder ATR, IV-vs-realized
             ├─ forecast.py   EWMA (GARCH-lite) forecast, labeled estimate
             ├─ sizing.py     vol-target weight, capped, paper only
             └─ report.py     analyze() assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
which canonical fields were mapped, which are missing, parse-error counts,
invalid-OHLC-bar count and the date range. A metric whose inputs are
absent returns `{"value": null, "available": false, "reason": "..."}` —
the agent is instructed (SYSTEM_PROMPT.md) to quote that reason, not fill
the gap. Implied vol is the sharpest case: it is never fetched or
invented, only taken from `--iv`/`--iv-pct` or an `implied_vol` column.

## Input schema

Canonical fields: `date, open, high, low, close, volume, implied_vol`
(decimal, e.g. `0.25`), `implied_vol_pct` (percent, e.g. `25`).
Auto-detection matches common aliases (`adj_close/price/last` → `close`;
`iv/implied_volatility` → `implied_vol`; full table in `ingest.ALIASES`).
Headers are normalized (case/space/hyphen-insensitive), CSV comment lines
starting with `#` are skipped (a `# SYNTHETIC` comment labels the dataset
as sample data in every output), delimiters are sniffed, bars are sorted
by date when dates parse, and JSON lists of bar objects are also accepted.
`--map field=column,...` overrides detection; unknown fields/columns are
clean errors naming the actual columns.

Bars are assumed to be one instrument at one bar interval (daily by
default). Prices must be positive; bars with `high < low` or open/close
outside `[low, high]` are counted as invalid in coverage and excluded
from the estimators that would use them. Adjust for splits/dividends
before ingest if that matters — the tool cannot tell.

## Metric definitions (and their limits)

All vols annualize with `sqrt(periods_per_year)`, default 252.

| Metric | Definition | Needs |
|---|---|---|
| Close-to-close | sample stdev of log close returns | close, ≥3 bars |
| Parkinson | `sqrt(mean(ln(H/L)²) / (4 ln 2))` | high + low |
| Garman-Klass | `sqrt(mean(0.5·ln(H/L)² − (2 ln 2 − 1)·ln(C/O)²))`; negative mean variance → unavailable, not a fake vol | open + high + low + close |
| Rolling vol | close-to-close over a rolling window (default 20 returns); percentile rank = share of rolling values ≤ latest | close, ≥ window returns |
| Regime | percentile bands vs own history: <20 low, 20–<50 normal, 50–<80 elevated, 80–<95 high, ≥95 extreme; needs ≥10 rolling points | rolling vol |
| ATR | Wilder-smoothed true range (default 14), plus ATR % of last close | high + low + close |
| IV vs realized | `IV − RV` in vol points + IV/RV ratio; RV basis is latest rolling vol (full sample also reported) | supplied IV + close |
| EWMA forecast | `σ²ₜ = λσ²ₜ₋₁ + (1−λ)r²ₜ₋₁`, λ default 0.94, init = variance of first ≤20 returns | close, ≥6 bars |
| Vol-target size | `weight = target_vol / estimated_vol`, capped at `--max-weight` (default 1.0 = no leverage); paper notional/shares | close + target + portfolio |

Honest caveats baked into output:

- Range-based estimators (Parkinson, Garman-Klass) assume continuous
  trading and no overnight gaps; they can understate vol when gaps
  dominate. Close-to-close is noisier on short windows.
- Regime is **relative to this dataset's own history** — "low" for a
  volatile asset can still be high in absolute terms. It is not a trading
  signal.
- IV is forward-looking, realized is backward-looking; a spread is
  descriptive only, not evidence options are cheap/expensive and not a
  recommendation. IV tenor/strike matching is the supplier's problem —
  the tool uses the single IV value given.
- EWMA is the GARCH-lite/IGARCH special case: λ is caller-chosen, **not
  fitted** by maximum likelihood, and there is no mean reversion, so the
  multi-step forecast is flat (horizon vol scales by `sqrt(horizon)`).
  A fitted GARCH(1,1) is not implemented and not claimed.
- Vol targeting does not guarantee the target vol or any return;
  realized vol will differ. Sizing is paper math — fractional shares,
  no fees/slippage/taxes, no order placed.

## LangChain tools

`volatility/langchain_tools.py`: `analyze_dataset(path, mapping="")`,
`realized_volatility(path, window=0)`, `vol_regime(path, window=20)`,
`paper_position_size(path, target_vol, portfolio_value)` — JSON strings,
wrapped with `@tool` when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing
coverage and missing fields, naming estimator + window behind every vol,
labeling EWMA output a model estimate and sizing paper-only, never
inventing IV or promising profits, and calling synthetic data synthetic
every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m volatility demo` runs the full pipeline on
`examples/synthetic_ohlcv.csv` — **generated sample bars (seed 42), not
Erik's or any real instrument's data** (see `examples/README.md`): 260
fake business days, calm → vol spike → calm-low, with a synthetic
`implied_vol` column. Rerun 2026-12-24:

- 260 bars, 2025-01-06..2026-01-02, 0 invalid bars, synthetic labeled
- Realized vol, full sample: close-to-close **22.66%**, Parkinson
  **24.94%**, Garman-Klass **26.13%** (annualized)
- Last 20 returns: close-to-close **10.65%**, Parkinson **10.85%**,
  Garman-Klass **11.39%** — the calm tail after the spike
- Rolling 20-return vol: latest 10.65%, **percentile rank 10.0** vs 240
  rolling points (median 17.20%, max 49.26% during the spike) → regime
  **low** (relative to this sample's own history)
- ATR(14) **1.2795**, 1.15% of last close 111.02
- IV vs realized: synthetic IV 15.52% vs rolling RV 10.65% → spread
  **+4.87 vol points**, ratio 1.46 (descriptive only)
- EWMA forecast (model estimate, λ=0.94 unfitted): **13.92%** annualized
  next-bar vol
- Paper vol-target sizing at 10% target on 10,000: weight **93.86%**
  (uncapped, under the 1.0 cap), paper notional **9,386.15**, ~84.54
  fractional shares — sample-data arithmetic, no order, no promise

## Testing

14 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
CSV ingest + alias headers + `--map` override/errors + synthetic
labeling, close-to-close/Parkinson/Garman-Klass hand-checked against
independent recomputation, missing high/low/open → unavailable (never
invented), rolling points + percentile rank, regime band boundaries,
Wilder ATR hand-checked, IV spread from caller/column/missing +
percent-as-decimal refusal, EWMA estimate labeling + λ validation,
vol-target sizing + no-leverage cap + validation, every CLI subcommand +
exit codes, demo on the synthetic example, LangChain tools as plain
functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the OHLCV CSV. No market-data,
  options, or broker connectors are built or claimed; adding one is a
  separate, explicitly-approved step with its own credentials.
- **Paper/education only:** no orders, no investment advice, no profit
  promises, no cheap/expensive options calls, no trading signals.
- Single instrument, single bar interval per file; no corporate-action
  adjustment, no intraday session handling, no multi-asset covariance or
  portfolio vol.
- EWMA λ is not fitted and there is no GARCH(1,1) MLE, no vol-of-vol, no
  confidence intervals — forecasts are point estimates with stated method.
- Single-file, in-memory analysis: right-sized for exports up to roughly
  hundreds of thousands of bars, not a tick database.

## License

MIT — see LICENSE.
