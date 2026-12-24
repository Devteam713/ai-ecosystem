# Examples — SYNTHETIC sample data

`synthetic_book.json` is **synthetic, generated sample data** (seed 3):
invented positions (AAA/BBB/CCC/DDD — DDD deliberately has no stop),
invented return series (AAA/BBB correlated, CCC independent), an invented
equity curve and P&L. It is **not Erik's book**. `"_synthetic": true`
makes the tool label it in coverage output. The tight `max_heat_pct: 3.0`
limit is set so the paper kill-switch demonstrably fires.

Run: `python3 -m riskmanager demo`
