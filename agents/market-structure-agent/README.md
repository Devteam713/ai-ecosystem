# Market Structure Agent

Market-structure analytics over OHLCV bars **you supply** as a CSV/JSON
export: trend/range/transition regime classification, fractal swing
highs/lows, support/resistance zones **derived** from clustered swing
prices (method stated in every output), Wilder ATR with volatility
context vs the dataset's own history, and structure-break flags.
Coverage is reported first and every missing input is marked
**unavailable**, never invented. Python 3.12, standard library only; no
database, no connectors, no network, no live market-data feed. Original
code. Team 5 (Trading Research) of Erik's agent fleet.

**Paper/education only.** Nothing here places orders, connects to a
broker, gives investment advice, or promises profits. Levels and regime
labels are descriptive geometry/heuristic classification of supplied
bars — not predictions and not trading signals. The gate to real numbers
is explicit: **Erik supplies an OHLCV CSV** and this computes on it. The
bundled example data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/market-structure-agent
python3 -m marketstructure demo                          # labeled synthetic sample
python3 -m marketstructure analyze  path/to/ohlcv.csv    # everything, JSON
python3 -m marketstructure regime   path/to/ohlcv.csv    # --fast 20 --slow 50
python3 -m marketstructure swings   path/to/ohlcv.csv --k 2
python3 -m marketstructure levels   path/to/ohlcv.csv --tolerance-pct 0.5
python3 -m marketstructure atr      path/to/ohlcv.csv --period 14
python3 -m marketstructure breaks   path/to/ohlcv.csv
python3 -m marketstructure report   path/to/ohlcv.csv    # Markdown (--format json, --out)
python3 -m marketstructure analyze odd.csv --map close=last_px,date=when,high=hi,low=lo
python3 -m unittest discover -s tests -v                 # 11 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable metrics are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Architecture

```
OHLCV CSV/JSON ─▶ ingest.py     schema mapping (aliases + --map override),
                                typed parsing, coverage, invalid-bar count
                  └─ structure.py  regime (SMA + efficiency ratio), fractal
                                   swings, clustered S/R zones, Wilder
                                   ATR + percentile context, break flags
                  └─ report.py     analyze() assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  3 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py       Agent Learning Core feedback hook (see LEARNING.md)
```

Design invariant: **coverage before conclusions.** Every result carries
mapped/missing fields, parse errors, invalid-OHLC-bar count, date range
and the synthetic label when present. A metric whose inputs are absent
returns `{"value": null, "available": false, "reason": "..."}`.

## Input schema

Canonical fields: `date, open, high, low, close, volume`. Aliases are
auto-detected (`adj_close/price/last/last_px` → `close`; `hi/lo` →
high/low; full table in `ingest.ALIASES`). Headers are normalized,
`#` comment lines skipped (a `# SYNTHETIC` comment labels the dataset as
sample data in every output), delimiters sniffed, bars sorted by date,
JSON lists of bar objects (or `{"bars": [...]}`) accepted. `--map
field=column,...` overrides detection. One instrument, one bar interval
per file; adjust for splits/dividends before ingest if that matters.

## Method definitions (and their limits)

| Output | Method | Needs |
|---|---|---|
| Regime | Kaufman efficiency ratio over last 50 closes + close/SMA20/SMA50 alignment: trend if ER ≥ 0.30 and aligned, range if ER < 0.15, else transition | ≥51 closes |
| Swings | Fractal: high strictly extreme vs k=2 bars each side (ties excluded); close-based fallback if high/low missing, labeled | ≥2k+1 bars |
| S/R zones | Swing prices clustered within 0.5% tolerance; zone price = cluster mean, touches = swings in cluster, ranked by touches then distance | swings |
| ATR context | Wilder ATR(14); ATR% of last close ranked as percentile vs this dataset's own ATR% history (low/normal/elevated/high) | high+low+close |
| Break flags | Latest close vs last 5 swing highs/lows; swing sequence (HH/HL, LH/LL, mixed) from last two swings | swings |

Honest caveats baked into output:

- S/R zones are **derived geometry**, not order-flow/liquidity truth and
  not a prediction that price reacts at a level. Different k/tolerance
  gives different zones — parameters are printed with results.
- Regime is a heuristic over the supplied window only; "trend_up" on
  daily bars can be "range" on weekly bars. It is not a signal.
- Break flags describe a close beyond prior swings; no continuation or
  reversal claim follows.
- ATR percentile is relative to this dataset's own history — "high" for
  a quiet asset can be low in absolute terms.

## LangChain tools

`marketstructure/langchain_tools.py`: `analyze_structure(path,
mapping="")`, `derived_levels(path, k=2, tolerance_pct=0.5)`,
`market_regime(path, fast=20, slow=50)` — JSON strings, `@tool`-wrapped
when `langchain_core` is importable. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) requires citing coverage, labeling levels derived
with method, and calling synthetic data synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m marketstructure demo` on `examples/synthetic_ohlcv.csv` —
**generated sample bars (seed 7), not Erik's or any real instrument's
data**: 220 fake business days, range → uptrend → pullback. Rerun
2026-12-24:

- 220 bars, 2025-01-06..2025-11-07, 0 invalid bars, synthetic labeled
- Regime **transition**: last close 113.26 below SMA20 123.84 / SMA50
  124.83, efficiency ratio 0.2206, window change −8.65% (the synthetic
  pullback leg)
- ATR(14) **1.9147** = 1.69% of last close, **99.5th percentile** vs own
  history → vol context **high**
- 24 swing highs, 28 swing lows (fractal k=2)
- Top derived resistance candidate **110.23** (3 touches, −2.67% vs last
  close — i.e. below price after the pullback); 127.79 zone above (+12.83%)
- Top derived support candidate **119.09** (2 touches); break flag:
  `close_below_recent_swing_lows` (level 123.00), swing sequence mixed

All sample-data arithmetic; no live data claimed, no signal, no promise.

## Testing

11 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
ingest + synthetic labeling + alias/`--map`/errors, trend_up and range
regime classification, short-data regime unavailable, swings/levels
derived + method stated, ATR + missing high/low unavailable with
close-basis swing fallback, break flags, analyze shape/disclaimer, CLI
demo/report/exit codes, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the OHLCV CSV. No market-data or
  broker connector is built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- **Paper/education only:** no orders, no advice, no profit promises,
  no signals.
- Single instrument/interval per file; no corporate-action adjustment,
  no multi-timeframe confluence, no volume-profile/order-flow analysis.
- In-memory single-file analysis; right-sized for exports up to roughly
  hundreds of thousands of bars.

## License

MIT — see LICENSE.
