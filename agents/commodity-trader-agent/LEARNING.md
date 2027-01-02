# Learning — commodity-trader-agent
Feedback-driven adaptation, not ML. Experience log hash-chained at state/experience_log.jsonl; record outcomes via learning.py; bounded (+-20%) parameter proposals only after >=20 paper closes, audited, owner approval required to apply; drift = rolling win-rate vs backtest baseline, insufficient_data until 20 closes.

## Per-market retrain 2027-01-02
Strategy: Donchian trend breakout + SMA200/curve-proxy filter vs trend-pullback; seasonality not gated (too thin, labeled). Grid 9 configs, 18 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 335tr 48.36% win exp -0.5586% PF 0.873 equity $9153.38 maxDD -20.92%.
New: 184tr 33.15% win exp 0.6458% PF 1.229 equity $11320.18 maxDD -13.77% — **SUB-BAR**.
Modal trained config: `{"all": {"breakout_lb": 90, "curve_filter": false, "exit_sma": 30, "family": "breakout"}}`. Train-vs-OOS decay: train PF mean 1.97 -> OOS 1.229; train win mean 42.61% -> OOS 33.15%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
