# Options Trader Agent — AGENT.md
**Agent:** `options-trader-agent` **Role:** Options Trader **Department:** Trading Desk **Team:** Trading Research Team
**Extends:** existing options-trader-agent (pricing/Greeks/IV/payoffs) + real chain snapshot scan, forward paper journal.
**Paper only, defined-risk only.** No historical backtest claimed. Snapshot 2027-01-02 SPY spot 723.41, expiry 2027-02-19 DTE 48, candidates 0.
Live gate: 50 forward closes clearing bar + Erik approval + broker/options approval. Pushed to Devteam713/ai-ecosystem 2027-01-02 (Erik approved).

2027-01-02 stepped de-risk re-judge: underlying (SPY/QQQ/IWM/XLF) walk-forward OOS {'trades': 232, 'win_pct': 65.52, 'expectancy_pct': 1.6013, 'pf': 1.584, 'clears_bar': True, 'final_equity': 11880.7, 'max_dd_pct': -14.76, 'halted_entries': 0, 'derisked_entries': 150, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': 0.4056, 'alloc_weighted_pf': 1.244} — clears bar on underlying only; no chain backtest claimed, forward verdict at 50 closes.
