# Examples — SYNTHETIC sample data

Both files are **synthetic, generated sample data**. They are **not
Erik's data** and not any real company's records. Every number derived
from them describes the sample only.

- `synthetic_financials.csv` — 12 months (2025-07..2026-06) of a fake
  company in wide shape: revenue growing 3%/month from 380,000, cogs
  ratio rising 57.0% → 64.7% (deliberate margin compression), opex
  growing 1.2%/month, cash declining from 1,250,000 as operating cash
  flow stays negative (deliberate burn/runway alert), budget columns,
  units/customers/marketing spend, fixed/variable split and a stated
  2.4% monthly churn. The balance sheet balances by construction
  (equity is the plug). The `# SYNTHETIC` header makes the tool label
  it `synthetic_sample: true` in coverage output.
- `synthetic_long_format.csv` — the same kind of data in long /
  line-item shape (`period,statement,account,amount,budget_amount`),
  2 months, for testing the pivot path.

Run: `python3 -m cfofinance demo`
