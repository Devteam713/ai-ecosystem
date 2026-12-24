# Examples — SYNTHETIC sample data

All files here are **synthetic, generated sample data** with invented
prices (history: deterministic, seed 42). They are **not Erik's
holdings** and **not market quotes or market history**. Ticker labels
(BTC/ETH/SOL) are used only so the math reads naturally. Every number
derived from them describes the sample only.

- `synthetic_transactions.csv` — fake buys/sell with fees; the
  `# SYNTHETIC` header makes the tool label it `synthetic_sample: true`.
- `synthetic_prices.csv` — invented "current" prices for valuation.
- `synthetic_price_history.csv` — 52 fake weekly BTC prices for the
  DCA backtest and volatility/drawdown stats.

Never put a seed phrase, private key, or API key in an input file —
the tool refuses secret-shaped input, and secrets belong offline.

Run: `python3 -m cryptoagent demo`
