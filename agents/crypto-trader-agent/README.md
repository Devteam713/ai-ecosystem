# Crypto Trader Trader Agent
Paper-only crypto trader trader: real-data backtest (walk-forward OOS, costs in) + paper seed.
Extends: crypto-agent (existing: portfolio/DCA math, supplied-data) + dex-trading-agent (AMM paper) — this adds spot trend/reversion trader layer on public candles; no duplicate
Data: Coinbase public daily candles cached ~/workspace/historical-data/crypto/data/ (BTC 11.5y, alts 3-6y; Kraken daily capped ~720 bars)
Universe: XBT, ETH, SOL, XRP, DOGE, ADA, AVAX, LINK, LTC, NEAR, SUI, UNI, AAVE, INJ, SEI, TIA, PEPE, WIF. Cost 26bps/side. Stepped de-risk x0.5@-5%DD/x0.25@-10%DD, exits run, entries never stranded.
Bar win>=60% + expectancy>0 + PF>=1.2 + >=50 OOS. 2027-01-02 verdict (stepped de-risk): **SUB-BAR — paper-track only, not a live signal**
OOS stepped de-risk: `{'trades': 433, 'win_pct': 51.27, 'expectancy_pct': 1.1668, 'pf': 1.145, 'clears_bar': False, 'final_equity': 11495.75, 'max_dd_pct': -22.58, 'halted_entries': 0, 'derisked_entries': 352, 'dd_halt_pct': None, 'dd_derisk_steps': [[5, 0.5], [10, 0.25]], 'alloc_weighted_expectancy_pct': 0.1831, 'alloc_weighted_pf': 1.126}`  Legacy strict-halt diagnostic: `{'trades': 16, 'win_pct': 37.5, 'expectancy_pct': -2.6215, 'pf': 0.797, 'clears_bar': False, 'final_equity': 9771.34, 'max_dd_pct': -16.18, 'halted_entries': 862, 'derisked_entries': 0, 'dd_halt_pct': 5.0, 'dd_derisk_steps': None, 'alloc_weighted_expectancy_pct': -0.5683, 'alloc_weighted_pf': 0.898}`
Engine: `trader_engine.py` (stdlib, no network/orders/keys). Engine tests are pytest-style in `tests/test_trader.py`.
Spot only, no leverage, no wallet, no signing, no seed/key handling ever. Meme coins excluded (no daily history). <$1M avg dollar volume excluded per 2027-01-02 expanded backtest.

## CLI (paper only)

```bash
python3 -m cryptotrader demo
python3 -m cryptotrader signal examples/synthetic_bars.csv
python3 -m unittest discover -s tests
```

Demo is labeled synthetic, JSON on stdout, `paper_only: true`. Signal reads a supplied daily-bars CSV (`date,open,close`, at least 365 bars); missing/short/secret-shaped input fails closed with exit 2, never echoed.

No command places an order, connects to a broker/exchange, or uses a key. Missing data is reported unavailable, never invented. Spot only, no leverage, no wallet, no signing, no seed/key handling ever.

## Per-market retrain 2027-01-02
Strategy: trend/momentum + pullback-in-trend, vol regime cap + 365d drawdown guard (2022 lesson: no 2022 entries OOS). Grid 10 configs, 8 walk-forward folds (5y train/1y OOS, plateau-robust pick, costs in, stepped de-risk).
Old (same dip/RSI everywhere): 433tr 51.27% win exp 1.1668% PF 1.145 equity $11495.75 maxDD -22.58%.
New: 179tr 46.37% win exp 3.0415% PF 1.624 equity $15975.43 maxDD -12.43% — **SUB-BAR**.
Modal trained config: `{"all": {"family": "pullback", "fast": 50, "rsi_entry": 35, "slow": 200, "trail_pct": 25, "vol_cap": 150}}`. Train-vs-OOS decay: train PF mean 3.845 -> OOS 1.624; train win mean 58.92% -> OOS 46.37%.
Paper only; forward-paper schedule unchanged, new config applies next run (journal notes config change).
