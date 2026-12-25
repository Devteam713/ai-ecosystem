# Backtest Engine Agent

Runs no-lookahead backtests for Erik: MA cross, RSI reversion, breakout, VWAP trend, momentum; walk-forward; supplied OHLCV or explicit public Kraken candles. Python 3.12, standard library only. Trading Desk (CIO org),
Trading Research Team — Erik's personal backtesting team.

**Paper only — hard boundary.** No orders, no broker/exchange accounts,
no keys or seeds (secret-shaped input refused without echo). Nothing
here is financial advice or a profit promise.

**The 75% bar, honestly:** Erik's goal is a 75% winner. A 75% win rate
alone is NOT profit — 75 wins of +0.1% and 25 losses of -1% loses money.
A strategy only clears the bar with win rate >=75% AND expectancy > 0
AND profit factor >= 1.2 AND >= 50 trades AND out-of-sample expectancy
> 0. Most weeks the honest answer may be "none clears it yet."

## Quick start

```bash
cd ~/workspace/backtest-engine-agent
python3 -m backtestengine demo
python3 -m unittest discover -s tests -v
```

Demo data is synthetic and labeled `synthetic_sample` in output.
Real data: supplied OHLCV, or explicit public Kraken daily candles
(no key) where the CLI offers `--live`/`--live-pair`.

## Limits

Backtests simulate the past with stated fees/slippage; they do not
predict future results. Overfitting is the main enemy: bounded grids,
walk-forward selection on train only, out-of-sample scoring, and
multiple-testing warnings are built in, not optional.
