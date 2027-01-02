# ETF Trader Agent — AGENT.md
**Agent:** `etf-trader-agent`  **Role:** ETF Trader Trader  **Department:** Trading Desk  **Team:** Trading Research Team
**Extends/reuse:** stocks-etf-agent (existing combined equity/ETF analytics, supplied-data) — dedicated ETF trader split out; stocks stay with ensemble sleeves; no duplicate
**Data:** Yahoo adjusted daily cached ~/workspace/historical-data/stocks/ (SPY 33.9y) + OHLC.io daily cache for forward bars
**Paper only.** Backtest-first walk-forward OOS, costs in, bar win>=60%/expectancy>0/PF>=1.2/>=50 OOS,
Stepped de-risk [[5,0.5],[10,0.25]] (Erik approved 2027-01-02; dd_halt_pct=null). Verdict 2027-01-02 (stepped de-risk): CLEARS BAR under stepped de-risk — paper-track, forward verdict at 50 closes, not a live signal — OOS {'trades': 320, 'win_pct': 63.12, 'expectancy_pct': 1.5363, 'pf': 1.495, 'clears_bar': True, 'final_equity': 16582.63, 'max_dd_pct': -18.21, 'halted_entries': 0, 'derisked_entries': 243, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': 0.8281, 'alloc_weighted_pf': 1.686}; legacy strict-halt diagnostic {'trades': 16, 'win_pct': 56.25, 'expectancy_pct': -1.9398, 'pf': 0.733, 'clears_bar': False, 'final_equity': 9480.71, 'max_dd_pct': -13.6, 'halted_entries': 400, 'derisked_entries': 0, 'dd_halt_pct': 5.0, 'dd_derisk_steps': None, 'alloc_weighted_expectancy_pct': -1.4594, 'alloc_weighted_pf': 0.738}.
Learning: learning.py + hash-chained state/experience_log.jsonl, bounded proposals, audit, owner approval.
Handoffs: backtesting-agent, risk-manager-trading-agent, trade-journal-agent, broker-agent. Live gate:
50+ closed forward paper trades clearing bar + Erik approval + own keys host-env. Pushed to Devteam713/ai-ecosystem 2027-01-02 (Erik approved).

## Per-market retrain 2027-01-02
Strategy: winner dip-OR-RSI family kept, tuned per ETF class (broad/bond/sector selected separately per fold). Grid 6 configs, 26 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 320tr 63.12% win exp 1.5363% PF 1.495 equity $16582.63 maxDD -18.21%.
New: 412tr 70.39% win exp 2.2073% PF 1.814 equity $16268.7 maxDD -24.59% — **CLEARS BAR**.
Modal trained config: `{"broad": {"dip_pct": 8, "lookback": 21, "stop": 6, "tp": 12}, "bond": {"dip_pct": 12, "lookback": 90, "stop": 15, "tp": 25}, "sector": {"dip_pct": 8, "lookback": 21, "stop": 6, "tp": 12}}`. Train-vs-OOS decay: train PF mean 3.353 -> OOS 1.814; train win mean 73.2% -> OOS 70.39%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
