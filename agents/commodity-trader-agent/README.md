# Commodity Trader Trader Agent
Paper-only commodity trader trader: real-data backtest (walk-forward OOS, costs in) + paper seed.
Extends: NEW — no commodity agent in fleet (checked AGENTS_INDEX + workspace). Genuine gap.
Data: Yahoo adjusted daily: GLD cached (2004-), SLV/USO/UNG/DBC fetched 2027-01-02 into stage data cache with manifest. Commodity ETFs as spot proxy; futures roll/contango labeled, no futures trading.
Universe: GLD, SLV, USO, UNG, DBC. Cost 15bps/side. Stepped de-risk x0.5@-5%DD/x0.25@-10%DD, exits run, entries never stranded.
Bar win>=60% + expectancy>0 + PF>=1.2 + >=50 OOS. 2027-01-02 verdict (stepped de-risk): **SUB-BAR — paper-track only, not a live signal**
OOS stepped de-risk: `{'trades': 335, 'win_pct': 48.36, 'expectancy_pct': -0.5586, 'pf': 0.873, 'clears_bar': False, 'final_equity': 9153.38, 'max_dd_pct': -20.92, 'halted_entries': 0, 'derisked_entries': 282, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': -0.1177, 'alloc_weighted_pf': 0.908}`  Legacy strict-halt diagnostic: `{'trades': 39, 'win_pct': 43.59, 'expectancy_pct': -0.2507, 'pf': 0.936, 'clears_bar': False, 'final_equity': 10084.76, 'max_dd_pct': -7.51, 'halted_entries': 296, 'derisked_entries': 0, 'dd_halt_pct': 5.0, 'dd_derisk_steps': None, 'alloc_weighted_expectancy_pct': 0.1649, 'alloc_weighted_pf': 1.055}`
Engine: `trader_engine.py` (stdlib, no network/orders/keys). Engine tests are pytest-style in `tests/test_trader.py`.
Commodity-ETF proxy only (GLD/SLV/USO/UNG/DBC). USO/UNG suffer roll decay — labeled in every report. No futures, no leverage.

## CLI (paper only)

```bash
python3 -m commoditytrader demo
python3 -m commoditytrader signal examples/synthetic_bars.csv
python3 -m unittest discover -s tests
```

Demo is labeled synthetic, JSON on stdout, `paper_only: true`. Signal reads a supplied daily-bars CSV (`date,open,close`, at least 220 bars); missing/short/secret-shaped input fails closed with exit 2, never echoed.

No command places an order, connects to a broker/exchange, or uses a key. Missing data is reported unavailable, never invented. Commodity-ETF proxy only; USO/UNG roll decay labeled; no futures, no leverage.

## Per-market retrain 2027-01-02
Strategy: Donchian trend breakout + SMA200/curve-proxy filter vs trend-pullback; seasonality not gated (too thin, labeled). Grid 9 configs, 18 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 335tr 48.36% win exp -0.5586% PF 0.873 equity $9153.38 maxDD -20.92%.
New: 184tr 33.15% win exp 0.6458% PF 1.229 equity $11320.18 maxDD -13.77% — **SUB-BAR**.
Modal trained config: `{"all": {"breakout_lb": 90, "curve_filter": false, "exit_sma": 30, "family": "breakout"}}`. Train-vs-OOS decay: train PF mean 1.97 -> OOS 1.229; train win mean 42.61% -> OOS 33.15%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
