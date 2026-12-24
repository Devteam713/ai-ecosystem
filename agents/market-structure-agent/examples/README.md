# Examples — SYNTHETIC sample data

`synthetic_ohlcv.csv` is **synthetic, generated sample data** (deterministic,
seed 7). It is **not Erik's data** and not any real instrument's bars.

- 220 fake business days from 2025-01-06: ~70 range days, ~100 uptrend
  days, ~50 pullback days.
- The `# SYNTHETIC` header comment makes the tool label it
  `synthetic_sample: true` in coverage output.

Run: `python3 -m marketstructure demo`
