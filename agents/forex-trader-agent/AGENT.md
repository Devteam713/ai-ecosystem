# Forex Trader Agent — AGENT.md
**Agent:** `forex-trader-agent`  **Role:** Forex Trader Trader  **Department:** Trading Desk  **Team:** Trading Research Team
**Extends/reuse:** forex-agent (existing fleet agent: pip/sizing/margin/swap math, supplied-data only) — this adds the real-data trader layer; no duplicate
**Data:** OANDA practice daily candles cached in ~/workspace/historical-data/fx/ (2002-05 floor, 15 pairs; crosses subset = coordinate-best config from 2027-01-02 grid, downgraded sub-bar by 19y walk-forward — re-judged here)
**Paper only.** Backtest-first walk-forward OOS, costs in, bar win>=60%/expectancy>0/PF>=1.2/>=50 OOS,
Stepped de-risk [[5,0.5],[10,0.25]] (Erik approved 2027-01-02; dd_halt_pct=null). Verdict 2027-01-02 (stepped de-risk): SUB-BAR (win 59.14% < 60) — paper-track only, not a live signal — OOS {'trades': 394, 'win_pct': 59.14, 'expectancy_pct': 0.2413, 'pf': 1.282, 'clears_bar': False, 'final_equity': 10304.96, 'max_dd_pct': -10.69, 'halted_entries': 0, 'derisked_entries': 172, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': 0.0452, 'alloc_weighted_pf': 1.065}; legacy strict-halt diagnostic {'trades': 25, 'win_pct': 48.0, 'expectancy_pct': -1.1735, 'pf': 0.591, 'clears_bar': False, 'final_equity': 9407.1, 'max_dd_pct': -10.08, 'halted_entries': 392, 'derisked_entries': 0, 'dd_halt_pct': 5.0, 'dd_derisk_steps': None, 'alloc_weighted_expectancy_pct': -1.1663, 'alloc_weighted_pf': 0.592}.
Learning: learning.py + hash-chained state/experience_log.jsonl, bounded proposals, audit, owner approval.
Handoffs: backtesting-agent, risk-manager-trading-agent, trade-journal-agent, broker-agent. Live gate:
50+ closed forward paper trades clearing bar + Erik approval + own keys host-env. Pushed to Devteam713/ai-ecosystem 2027-01-02 (Erik approved).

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
