# Crypto Trader Agent — AGENT.md
**Agent:** `crypto-trader-agent`  **Role:** Crypto Trader Trader  **Department:** Trading Desk  **Team:** Trading Research Team
**Extends/reuse:** crypto-agent (existing: portfolio/DCA math, supplied-data) + dex-trading-agent (AMM paper) — this adds spot trend/reversion trader layer on public candles; no duplicate
**Data:** Coinbase public daily candles cached ~/workspace/historical-data/crypto/data/ (BTC 11.5y, alts 3-6y; Kraken daily capped ~720 bars)
**Paper only.** Backtest-first walk-forward OOS, costs in, bar win>=60%/expectancy>0/PF>=1.2/>=50 OOS,
Stepped de-risk [[5,0.5],[10,0.25]] (Erik approved 2027-01-02; dd_halt_pct=null). Verdict 2027-01-02 (stepped de-risk): SUB-BAR — paper-track only, not a live signal — OOS {'trades': 433, 'win_pct': 51.27, 'expectancy_pct': 1.1668, 'pf': 1.145, 'clears_bar': False, 'final_equity': 11495.75, 'max_dd_pct': -22.58, 'halted_entries': 0, 'derisked_entries': 352, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': 0.1831, 'alloc_weighted_pf': 1.126}; legacy strict-halt diagnostic {'trades': 16, 'win_pct': 37.5, 'expectancy_pct': -2.6215, 'pf': 0.797, 'clears_bar': False, 'final_equity': 9771.34, 'max_dd_pct': -16.18, 'halted_entries': 862, 'derisked_entries': 0, 'dd_halt_pct': 5.0, 'dd_derisk_steps': None, 'alloc_weighted_expectancy_pct': -0.5683, 'alloc_weighted_pf': 0.898}.
Learning: learning.py + hash-chained state/experience_log.jsonl, bounded proposals, audit, owner approval.
Handoffs: backtesting-agent, risk-manager-trading-agent, trade-journal-agent, broker-agent. Live gate:
50+ closed forward paper trades clearing bar + Erik approval + own keys host-env. Pushed to Devteam713/ai-ecosystem 2027-01-02 (Erik approved).
