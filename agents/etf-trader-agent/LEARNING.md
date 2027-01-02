# Learning — etf-trader-agent
Feedback-driven adaptation, not ML. Experience log hash-chained at state/experience_log.jsonl; record outcomes via learning.py; bounded (+-20%) parameter proposals only after >=20 paper closes, audited, owner approval required to apply; drift = rolling win-rate vs backtest baseline, insufficient_data until 20 closes.

## Per-market retrain 2027-01-02
Strategy: winner dip-OR-RSI family kept, tuned per ETF class (broad/bond/sector selected separately per fold). Grid 6 configs, 26 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 320tr 63.12% win exp 1.5363% PF 1.495 equity $16582.63 maxDD -18.21%.
New: 412tr 70.39% win exp 2.2073% PF 1.814 equity $16268.7 maxDD -24.59% — **CLEARS BAR**.
Modal trained config: `{"broad": {"dip_pct": 8, "lookback": 21, "stop": 6, "tp": 12}, "bond": {"dip_pct": 12, "lookback": 90, "stop": 15, "tp": 25}, "sector": {"dip_pct": 8, "lookback": 21, "stop": 6, "tp": 12}}`. Train-vs-OOS decay: train PF mean 3.353 -> OOS 1.814; train win mean 73.2% -> OOS 70.39%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
