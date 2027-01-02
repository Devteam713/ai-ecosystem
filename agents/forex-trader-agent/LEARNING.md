# Learning — forex-trader-agent
Feedback-driven adaptation, not ML. Experience log hash-chained at state/experience_log.jsonl; record outcomes via learning.py; bounded (+-20%) parameter proposals only after >=20 paper closes, audited, owner approval required to apply; drift = rolling win-rate vs backtest baseline, insufficient_data until 20 closes.

## Per-market retrain 2027-01-02
Strategy: crosses mean-reversion (z-score, long/short, vol cap, carry-proxy momentum filter) vs trend subfamily, train-selected per fold. Grid 12 configs, 20 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 394tr 59.14% win exp 0.2413% PF 1.282 equity $10304.96 maxDD -10.69%.
New: 923tr 58.07% win exp -0.0465% PF 0.929 equity $9101.72 maxDD -11.98% — **SUB-BAR**.
Modal trained config: `{"all": {"family": "mean_reversion", "vol_cap": 12, "z_entry": 1.75, "z_lb": 40}}`. Train-vs-OOS decay: train PF mean 1.056 -> OOS 0.929; train win mean 58.46% -> OOS 58.07%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
