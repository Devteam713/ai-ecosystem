# Commodity Trader Agent — AGENT.md
**Agent:** `commodity-trader-agent`  **Role:** Commodity Trader Trader  **Department:** Trading Desk  **Team:** Trading Research Team
**Extends/reuse:** NEW — no commodity agent in fleet (checked AGENTS_INDEX + workspace). Genuine gap.
**Data:** Yahoo adjusted daily: GLD cached (2004-), SLV/USO/UNG/DBC fetched 2027-01-02 into stage data cache with manifest. Commodity ETFs as spot proxy; futures roll/contango labeled, no futures trading.
**Paper only.** Backtest-first walk-forward OOS, costs in, bar win>=60%/expectancy>0/PF>=1.2/>=50 OOS,
Stepped de-risk [[5,0.5],[10,0.25]] (Erik approved 2027-01-02; dd_halt_pct=null). Verdict 2027-01-02 (stepped de-risk): SUB-BAR — paper-track only, not a live signal — OOS {'trades': 335, 'win_pct': 48.36, 'expectancy_pct': -0.5586, 'pf': 0.873, 'clears_bar': False, 'final_equity': 9153.38, 'max_dd_pct': -20.92, 'halted_entries': 0, 'derisked_entries': 282, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': -0.1177, 'alloc_weighted_pf': 0.908}; legacy strict-halt diagnostic {'trades': 39, 'win_pct': 43.59, 'expectancy_pct': -0.2507, 'pf': 0.936, 'clears_bar': False, 'final_equity': 10084.76, 'max_dd_pct': -7.51, 'halted_entries': 296, 'derisked_entries': 0, 'dd_halt_pct': 5.0, 'dd_derisk_steps': None, 'alloc_weighted_expectancy_pct': 0.1649, 'alloc_weighted_pf': 1.055}.
Learning: learning.py + hash-chained state/experience_log.jsonl, bounded proposals, audit, owner approval.
Handoffs: backtesting-agent, risk-manager-trading-agent, trade-journal-agent, broker-agent. Live gate:
50+ closed forward paper trades clearing bar + Erik approval + own keys host-env. Pushed to Devteam713/ai-ecosystem 2027-01-02 (Erik approved).

## Per-market retrain 2027-01-02
Strategy: Donchian trend breakout + SMA200/curve-proxy filter vs trend-pullback; seasonality not gated (too thin, labeled). Grid 9 configs, 18 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 335tr 48.36% win exp -0.5586% PF 0.873 equity $9153.38 maxDD -20.92%.
New: 184tr 33.15% win exp 0.6458% PF 1.229 equity $11320.18 maxDD -13.77% — **SUB-BAR**.
Modal trained config: `{"all": {"breakout_lb": 90, "curve_filter": false, "exit_sma": 30, "family": "breakout"}}`. Train-vs-OOS decay: train PF mean 1.97 -> OOS 1.229; train win mean 42.61% -> OOS 33.15%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
