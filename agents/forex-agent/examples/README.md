# Examples — SYNTHETIC sample data

`synthetic_prices.csv` is **generated sample data (seed 42)**: invented
EURUSD/GBPUSD/USDJPY daily prices for 60 days from 2026-01-05, built
from correlated random walks so the correlation command has something
realistic-shaped to chew on. It is not a live feed, not historical
market data, and not Erik's or any real account's data. The `# SYNTHETIC`
comment header makes every tool output label it synthetic.

The demo's journal trade, pip/margin/swap figures are likewise invented
round numbers chosen so the math can be hand-checked (see README).
