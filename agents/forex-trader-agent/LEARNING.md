# Learning — forex-trader-agent
Feedback-driven adaptation, not ML. Experience log hash-chained at state/experience_log.jsonl; record outcomes via learning.py; bounded (+-20%) parameter proposals only after >=20 paper closes, audited, owner approval required to apply; drift = rolling win-rate vs backtest baseline, insufficient_data until 20 closes.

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
