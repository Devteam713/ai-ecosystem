# Examples — SYNTHETIC sample data

Every file here is **synthetic, generated sample data** (seed 7). Tickers
ALPH/BETA/CORE/BOND are invented; prices are a random walk, not market data;
nothing here is Erik's holdings. The `# SYNTHETIC` header comment makes the
tool label each dataset `synthetic_sample: true` in its output.

- `synthetic_holdings.csv` — 4 invented holdings (2 stocks, 2 ETFs) with
  sector, annual dividend per share and expense ratio.
- `synthetic_prices.csv` / `synthetic_benchmark.csv` — 25 monthly invented
  price points (2024-01..2026-01) for backtest/risk/beta.
- `synthetic_targets.csv` — target weights summing to 100%.
- `synthetic_transactions.csv` — buys/sell for the FIFO tax-lot estimate.

Run: `python3 -m stocksetf demo`
