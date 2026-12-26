# Opportunity Scanner Agent

Erik's instruction: scan every trading opportunity it can find a win
on, test different strategies until a proven success rate. This agent
scans a broad universe — 20 public Kraken crypto pairs + Erik's
15-stock clever-fox watchlist and 10 index/sector ETFs (public Yahoo
daily, adjusted) — testing 26 bounded strategy variants per symbol
(MA cross, RSI mean-reversion, breakout, VWAP trend, momentum, and
Erik's dip-buy rules) walk-forward, out-of-sample only, fees+slippage,
no lookahead. Python 3.12, standard library only. Trading Desk (CIO
org), Trading Research Team — Erik's personal backtesting team.

**Paper only — hard boundary.** No orders, no broker/exchange
accounts, no keys or seeds (secret-shaped input refused without echo).
Nothing here is financial advice or a profit promise. A current
"setup" is a paper-tracking candidate, never a guaranteed win.

**"Proven", honestly:** OOS win rate >=75% AND expectancy >0 AND
profit factor >=1.2 AND >=50 OOS trades AND OOS expectancy >0. Until
every leg clears, candidates are labeled research only. Scanning
~1,100 symbol/variant combinations makes a lucky winner more likely
(multiple testing), not more proven — ranking shrinks expectancy by
sample size and every candidate shows win rate, expectancy, PF,
max drawdown and volatility together.

## Quick start

```bash
cd ~/workspace/opportunity-scanner-agent
python3 -m opportunityscanner demo                 # synthetic, labeled
python3 -m opportunityscanner scan --live --markdown
python3 -m unittest discover -s tests -v
```

## Limits

Daily bars only; Kraken history ~720 days, equities capped at the
last 1,500 bars. Survivorship bias: today's universe backtested over
past years excludes failed/delisted names. Unreachable symbols are
reported unavailable, never invented. Promotion gate: 50+ closed
paper trades + Erik's explicit approval; Rekit rules.
