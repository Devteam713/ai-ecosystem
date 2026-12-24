# Examples — SYNTHETIC sample data

The file in this directory is **synthetic, generated sample data**
(deterministic formulas, no seed). It is **not Erik's data** and not any
real business's records. It exists so the demo and tests have something to
compute on; every number derived from it describes the sample only.

- `synthetic_transactions.csv` — 90 monthly-aggregate rows, 2026-01..2026-06:
  revenue and COGS by product (Widget, Service Pack) and channel (online,
  retail) with quantities, five opex lines (Rent, Payroll, Marketing,
  Software, Utilities), and other income/expense (interest). The
  `# SYNTHETIC` header comment makes the tool label it
  `synthetic_sample: true` in coverage output.
- Timing tags are deliberate: revenue/COGS and Payroll are tagged
  `accrual`, the rest `cash`, so cash/accrual basis views are partial by
  construction — they demonstrate the labeled filter, not a conversion.

Run: `python3 -m profitloss demo`
