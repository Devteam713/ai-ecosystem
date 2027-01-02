# Options Trader Agent — AGENT.md
**Agent:** `options-trader-agent` **Role:** Options Trader **Department:** Trading Desk **Team:** Trading Research Team
**Extends:** existing options-trader-agent (pricing/Greeks/IV/payoffs) + real chain snapshot scan, forward paper journal.
**Paper only, defined-risk only.** No historical backtest claimed. Snapshot 2027-01-02 SPY spot 723.41, expiry 2027-02-19 DTE 48, candidates 0.
Live gate: 50 forward closes clearing bar + Erik approval + broker/options approval. Pushed to Devteam713/ai-ecosystem 2027-01-02 (Erik approved).

2027-01-02 stepped de-risk re-judge: underlying (SPY/QQQ/IWM/XLF) walk-forward OOS {'trades': 232, 'win_pct': 65.52, 'expectancy_pct': 1.6013, 'pf': 1.584, 'clears_bar': True, 'final_equity': 11880.7, 'max_dd_pct': -14.76, 'halted_entries': 0, 'derisked_entries': 150, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': 0.4056, 'alloc_weighted_pf': 1.244} — clears bar on underlying only; no chain backtest claimed, forward verdict at 50 closes.

## Per-market retrain 2027-01-02
Strategy: IV-rank proxy (realized-vol rank) premium vs directional regime on underlying; defined-risk chain layer unchanged, no chain backtest claimed. Grid 12 configs, 29 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 232tr 65.52% win exp 1.6013% PF 1.584 equity $11880.7 maxDD -14.76%.
New: 468tr 56.41% win exp 0.6486% PF 1.301 equity $12110.22 maxDD -11.58% — **SUB-BAR (underlying proxy only; chain verdict at 50 forward closes)**.
Modal trained config: `{"all": {"premium_only": false, "rv_rank_hi": 60, "sma": 200, "stop": 10, "tp": 20}}`. Train-vs-OOS decay: train PF mean 2.122 -> OOS 1.301; train win mean 62.39% -> OOS 56.41%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
