# Examples — SYNTHETIC sample data

Everything in this directory is **synthetic, generated sample data**
(deterministic, seed 42). It is **not real market data**, not any
ticker's history, and not Erik's trades. It exists so the demo and tests
have something to compute on; every number derived from it describes the
sample only and proves nothing about any strategy.

- `synthetic_ohlcv.csv` — 504 weekday bars of a random walk with
  sinusoidal drift regimes, occasional sharp dips and jumps, so SMA
  crossover, RSI mean-reversion and breakout strategies all trade. The
  `# SYNTHETIC` header comment makes the tool label it
  `synthetic_sample: true` in coverage output. Regenerate with
  `python3 examples/make_synthetic.py` (same seed, same file).
- `custom_rule.json` — an example custom rule (SMA(20) trend cross with an RSI filter;
  see file). An example of the schema, not a recommendation.
- `make_synthetic.py` — the generator, kept so the sample's provenance
  is auditable.

Run: `python3 -m backtesting demo`
