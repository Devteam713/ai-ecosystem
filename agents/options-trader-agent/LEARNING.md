# Learning — options-trader-agent
Feedback-driven, not ML. Hash-chained experience log; bounded proposals after >=20 closes, audited, owner approval.

## Per-market retrain 2027-01-02
Strategy: IV-rank proxy (realized-vol rank) premium vs directional regime on underlying; defined-risk chain layer unchanged, no chain backtest claimed. Grid 12 configs, 29 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 232tr 65.52% win exp 1.6013% PF 1.584 equity $11880.7 maxDD -14.76%.
New: 468tr 56.41% win exp 0.6486% PF 1.301 equity $12110.22 maxDD -11.58% — **SUB-BAR (underlying proxy only; chain verdict at 50 forward closes)**.
Modal trained config: `{"all": {"premium_only": false, "rv_rank_hi": 60, "sma": 200, "stop": 10, "tp": 20}}`. Train-vs-OOS decay: train PF mean 2.122 -> OOS 1.301; train win mean 62.39% -> OOS 56.41%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
