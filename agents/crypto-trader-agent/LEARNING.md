# Learning — crypto-trader-agent
Feedback-driven adaptation, not ML. Experience log hash-chained at state/experience_log.jsonl; record outcomes via learning.py; bounded (+-20%) parameter proposals only after >=20 paper closes, audited, owner approval required to apply; drift = rolling win-rate vs backtest baseline, insufficient_data until 20 closes.

## Per-market retrain 2027-01-02
Strategy: trend/momentum + pullback-in-trend, vol regime cap + 365d drawdown guard (2022 lesson: no 2022 entries OOS). Grid 10 configs, 8 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 433tr 51.27% win exp 1.1668% PF 1.145 equity $11495.75 maxDD -22.58%.
New: 179tr 46.37% win exp 3.0415% PF 1.624 equity $15975.43 maxDD -12.43% — **SUB-BAR**.
Modal trained config: `{"all": {"family": "pullback", "fast": 50, "rsi_entry": 35, "slow": 200, "trail_pct": 25, "vol_cap": 150}}`. Train-vs-OOS decay: train PF mean 3.845 -> OOS 1.624; train win mean 58.92% -> OOS 46.37%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
