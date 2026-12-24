# Examples — SYNTHETIC sample data

`synthetic_ohlcv.csv` is **synthetic, generated sample data** (deterministic,
seed 42). It is **not Erik's data** and not any real instrument's bars. It
exists so the demo and tests have something to compute on; every number
derived from it describes the sample only.

- 260 fake business days from 2025-01-06: ~170 calm days (1% daily sigma),
  ~45 vol-spike days (2.8% daily sigma), then ~45 calm-low days (0.6%).
- Columns: date, open, high, low, close, volume, implied_vol (the IV column
  is synthetic too). The `# SYNTHETIC` header comment makes the tool label
  it `synthetic_sample: true` in coverage output.

Run: `python3 -m volatility demo`
