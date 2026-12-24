# Examples — SYNTHETIC sample data

Every file here is **synthetic, invented sample data**: fictional
brokers (Alpha/Beta/Gamma Example), an invented tick series, an
invented fee statement, and invented paper fills. None of it is
Erik's data, any real broker's terms, or real market data. The
`# SYNTHETIC` header comment makes the tool label each dataset
`synthetic_sample: true` in coverage output.

- `synthetic_brokers.csv` — 3 fictional brokers; Gamma deliberately
  omits `margin_rate_pct` to show unavailable/renormalized scoring.
- `synthetic_ticks.csv` — 7 invented ticks (100.00 down to 98.40,
  back to 99.60) for market/limit/stop paper fills.
- `synthetic_statement.csv` — expected vs charged fees, including
  two discrepancies, one quantity x fee_per_unit row, and one row
  with no expected fee (unavailable, not flagged).
- `synthetic_fills.csv` — paper fills with latency, one partial,
  one unfilled, one price-improved fill.

Run: `python3 -m broker demo`
