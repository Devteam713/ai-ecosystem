# Commodity Trader Trader Agent
Paper-only commodity trader trader: real-data backtest (walk-forward OOS, costs in) + paper seed.
Extends: NEW — no commodity agent in fleet (checked AGENTS_INDEX + workspace). Genuine gap.
Data: Yahoo adjusted daily: GLD cached (2004-), SLV/USO/UNG/DBC fetched 2027-01-02 into stage data cache with manifest. Commodity ETFs as spot proxy; futures roll/contango labeled, no futures trading.
Universe: GLD, SLV, USO, UNG, DBC. Cost 15bps/side. Stepped de-risk x0.5@-5%DD/x0.25@-10%DD, exits run, entries never stranded.
Bar win>=60% + expectancy>0 + PF>=1.2 + >=50 OOS. 2027-01-02 verdict (stepped de-risk): **SUB-BAR — paper-track only, not a live signal**
OOS stepped de-risk: `{'trades': 335, 'win_pct': 48.36, 'expectancy_pct': -0.5586, 'pf': 0.873, 'clears_bar': False, 'final_equity': 9153.38, 'max_dd_pct': -20.92, 'halted_entries': 0, 'derisked_entries': 282, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': -0.1177, 'alloc_weighted_pf': 0.908}`  Legacy strict-halt diagnostic: `{'trades': 39, 'win_pct': 43.59, 'expectancy_pct': -0.2507, 'pf': 0.936, 'clears_bar': False, 'final_equity': 10084.76, 'max_dd_pct': -7.51, 'halted_entries': 296, 'derisked_entries': 0, 'dd_halt_pct': 5.0, 'dd_derisk_steps': None, 'alloc_weighted_expectancy_pct': 0.1649, 'alloc_weighted_pf': 1.055}`
Run: `python3 -m pytest tests/ -q` · engine `trader_engine.py` (stdlib, no network/orders/keys).
Commodity-ETF proxy only (GLD/SLV/USO/UNG/DBC). USO/UNG suffer roll decay — labeled in every report. No futures, no leverage.
