# Forex Trader Trader Agent
Paper-only forex trader trader: real-data backtest (walk-forward OOS, costs in) + paper seed.
Extends: forex-agent (existing fleet agent: pip/sizing/margin/swap math, supplied-data only) — this adds the real-data trader layer; no duplicate
Data: OANDA practice daily candles cached in ~/workspace/historical-data/fx/ (2002-05 floor, 15 pairs; crosses subset = coordinate-best config from 2027-01-02 grid, downgraded sub-bar by 19y walk-forward — re-judged here)
Universe: EUR_GBP, EUR_JPY, GBP_JPY, EUR_CHF, AUD_JPY, EUR_AUD, GBP_CHF, AUD_NZD. Cost 3bps/side. Stepped de-risk x0.5@-5%DD/x0.25@-10%DD, exits run, entries never stranded.
Bar win>=60% + expectancy>0 + PF>=1.2 + >=50 OOS. 2027-01-02 verdict (stepped de-risk): **SUB-BAR (win 59.14% < 60) — paper-track only, not a live signal**
OOS stepped de-risk: `{'trades': 394, 'win_pct': 59.14, 'expectancy_pct': 0.2413, 'pf': 1.282, 'clears_bar': False, 'final_equity': 10304.96, 'max_dd_pct': -10.69, 'halted_entries': 0, 'derisked_entries': 172, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': 0.0452, 'alloc_weighted_pf': 1.065}`  Legacy strict-halt diagnostic: `{'trades': 25, 'win_pct': 48.0, 'expectancy_pct': -1.1735, 'pf': 0.591, 'clears_bar': False, 'final_equity': 9407.1, 'max_dd_pct': -10.08, 'halted_entries': 392, 'derisked_entries': 0, 'dd_halt_pct': 5.0, 'dd_derisk_steps': None, 'alloc_weighted_expectancy_pct': -1.1663, 'alloc_weighted_pf': 0.592}`
Engine: `trader_engine.py` (stdlib, no network/orders/keys). Engine tests are pytest-style in `tests/test_trader.py`.
Forward paper already running separately (OANDA practice sleeve winner_crosses, cron Mon-Fri 17:30 CT, verdict at 50 closes). This agent must not place practice orders itself; it reads candles and journals paper signals. Live FX refused in code (no order surface).

## CLI (paper only)

```bash
python3 -m forextrader demo
python3 -m forextrader signal examples/synthetic_bars.csv
python3 -m unittest discover -s tests
```

Demo is labeled synthetic, JSON on stdout, `paper_only: true`. Signal reads a supplied daily-bars CSV (`date,open,close`, at least 60 bars); missing/short/secret-shaped input fails closed with exit 2, never echoed.

No command places an order, connects to a broker/exchange, or uses a key. Missing data is reported unavailable, never invented. Live FX refused; no practice/live orders placed by this agent.

## Per-market retrain 2027-01-02
Strategy: crosses mean-reversion (z-score, long/short, vol cap, carry-proxy momentum filter) vs trend subfamily, train-selected per fold. Grid 12 configs, 20 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 394tr 59.14% win exp 0.2413% PF 1.282 equity $10304.96 maxDD -10.69%.
New: 923tr 58.07% win exp -0.0465% PF 0.929 equity $9101.72 maxDD -11.98% — **SUB-BAR**.
Modal trained config: `{"all": {"family": "mean_reversion", "vol_cap": 12, "z_entry": 1.75, "z_lb": 40}}`. Train-vs-OOS decay: train PF mean 1.056 -> OOS 0.929; train win mean 58.46% -> OOS 58.07%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).

## Decision 2027-01-02 — forex reverted, 60% bar kept for all
Erik decision: revert forex to the old dip/RSI config and keep the 60% win bar for all agents including trend systems.
Reverted from crosses mean-reversion (923tr 58.07% win exp -0.0465% PF 0.929) to winner dip-OR-RSI modal params `{"lookback": 42, "dip_pct": 5, "tp": 12, "stop": 6, "trail_arm": 12.0, "trail_drop": 8.0, "rsi_period": 14, "rsi_oversold": 30.0, "rsi_exit": 55.0}` (394tr 59.14% win exp +0.2413% PF 1.282 equity $10304.96 maxDD -10.69%, stepped de-risk). Still **SUB-BAR** (win 59.14% < 60) — paper-track only.
Bar unchanged for every trader agent: win>=60% + expectancy>0 + PF>=1.2 + >=50 OOS. Crypto/commodity trend agents therefore stay sub-bar on win despite positive expectancy/PF; no trend exception.
Other four trader agents unchanged. Paper only; forward journal carries a config_change record for the revert.
