# CFO Finance Agent

Corporate finance over financials **you supply** as CSV/JSON: P&L,
balance sheet and cash-flow statements, burn rate + runway, budget vs
actual variance, unit economics, break-even, a 13-week rolling cash
forecast with explicit assumptions, and threshold alerts (low runway,
margin compression, and more). Coverage is reported first and every
missing input is marked **unavailable** with a reason, never invented.
Python 3.12, standard library only; no database, no connectors, no
network. Original code, no vendor branding.

This is **company** finance. It is distinct from the personal-finance
Firefly/Rekit Advisor work: no Plaid, no personal accounts, no trading.

The gate to real numbers is explicit: **Erik supplies a CSV/JSON export**
(from QuickBooks, a spreadsheet, wherever) and this computes on it.
Nothing here connects to a bank, accounting system or payment provider
or claims to; the bundled example data is labeled synthetic everywhere
it appears.

## Quick start

```bash
cd ~/workspace/cfo-finance-agent
python3 -m cfofinance demo                                     # labeled synthetic sample
python3 -m cfofinance analyze        path/to/financials.csv    # everything, JSON
python3 -m cfofinance statements     path/to/financials.csv    # P&L + balance sheet + cash flow
python3 -m cfofinance runway         path/to/financials.csv --window 3
python3 -m cfofinance variance       path/to/financials.csv [--budget budget.csv]
python3 -m cfofinance unit-economics path/to/financials.csv
python3 -m cfofinance break-even     path/to/financials.csv
python3 -m cfofinance forecast13     path/to/financials.csv \
    [--starting-cash 650000] [--weekly-inflow 120000] [--weekly-outflow 125000] \
    [--inflow-growth-pct 0.5] [--one-off 4:-40000,9:100000]
python3 -m cfofinance alerts         path/to/financials.csv \
    [--runway-warn-months 12] [--runway-critical-months 6] [--margin-drop-pp 3]
python3 -m cfofinance report         path/to/financials.csv    # Markdown
python3 -m cfofinance report         path/to/financials.csv --format json --out report.json
python3 -m unittest discover -s tests -v                       # 17 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable figures are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Input shapes

**Wide** — one row per period:

```csv
period,revenue,cogs,opex,depreciation_amortization,interest_expense,tax_expense,other_income,cash,current_assets,total_assets,current_liabilities,total_liabilities,equity,operating_cash_flow,investing_cash_flow,financing_cash_flow,capex,budget_revenue,budget_cogs,budget_opex,units_sold,customers,new_customers,marketing_spend,fixed_costs,price_per_unit,variable_cost_per_unit,churn_rate_pct
2026-06,526008.87,340327.74,196116.48,...
```

Only `period` is required; every other column is optional and the
figures that need it report unavailable without it. Common aliases map
automatically (`total_revenue`→revenue, `cost_of_goods_sold`→cogs,
`operating_expenses`→opex, `cash_and_equivalents`→cash, `ocf`→
operating_cash_flow, …; full table in `ingest.ALIASES`). Headers are
case/space-insensitive, `#` comment lines are skipped (a `# SYNTHETIC`
comment labels the dataset synthetic in every output), delimiters are
sniffed, money parses `$1,200.50` and `(50)` negatives, periods parse
`YYYY-MM`, ISO dates, `Jan 2026`, etc. JSON accepts a list of objects
or `{"records"|"data"|"rows"|"periods": [...]}` (plus `"synthetic": true`).

**Long / line-item** — one row per account per period, pivoted into the
same per-period records (see `examples/synthetic_long_format.csv`):

```csv
period,statement,account,amount,budget_amount
2026-06,pnl,revenue,110000,108000
2026-06,balance_sheet,cash,231000,
```

Duplicate periods: flow fields (P&L, cash flow, units, spend, budgets)
are summed; balance-sheet / point-in-time fields take the last value.
That rule is stated in coverage output. Unmapped columns/accounts are
listed, not silently dropped.

## What it computes (and its limits)

| Area | Definition | Needs |
|---|---|---|
| Gross profit / margin | revenue − cogs; ÷ revenue | revenue, cogs |
| Operating income | gross profit − opex | + opex |
| Net income | operating − D&A − interest − tax + other income. Absent optional lines are **not** assumed zero unless `--assume-zero-optional`, and then the assumption is printed | all four optional lines, or the flag |
| EBITDA approx | operating income + D&A, with a verify-your-chart-of-accounts caveat (wrong if D&A already sits inside opex) | operating income, D&A |
| Balance sheet | latest period; working capital, current ratio, debt/equity, accounting-identity check `assets − (liabilities + equity)` with balanced flag | respective fields; current assets summed from components (labeled) if not reported |
| Free cash flow | operating cash flow − \|capex\|. Investing cash flow is never assumed to be capex | OCF, capex |
| Burn / runway | three bases kept separate: net cash (all 3 CF sections), operating, P&L accrual; trailing `--window` months. Runway = latest cash ÷ monthly burn. Burn ≤ 0 → "not burning on this basis", never a fake infinite runway. Gross burn = cogs+opex, labeled an accrual proxy | cash + basis data |
| Budget variance | actual − budget, $ and %, favorable by direction (revenue/OCF above budget good; cogs/opex above budget bad). Budget from `budget_*` columns or `--budget FILE` | budget data |
| Unit economics | revenue/cogs/gross-profit per unit; CAC = marketing spend ÷ **new** customers (spend per existing customer reported separately, never relabeled CAC); LTV = avg monthly gross profit/customer ÷ churn — **unavailable without an explicit `churn_rate_pct`** | units / new_customers / churn as applicable |
| Break-even | fixed ÷ contribution per unit (price − variable cost, or (revenue−cogs)/units with the "cogs fully variable" assumption printed); break-even revenue, margin of safety. Contribution ≤ 0 → no finite break-even, said plainly. No fixed/variable split is inferred from opex/cogs | fixed_costs + contribution inputs |
| 13-week forecast | week-by-week ending cash, minimum-cash week, first negative week, ±10% inflow sensitivity. Inflow/outflow explicit, or derived (avg monthly revenue and cogs+opex × 12/52) and labeled proxies — revenue is not collections, accrual expense is not payments, capex/debt/tax excluded unless added via `--one-off week:amount`. Every assumption echoed | starting cash + inflow/outflow or history |
| Alerts | low runway (warn <12mo, critical <6mo, net-cash basis), margin compression (latest gross margin ≥3pp below prior-3 average **or** vs 6 periods back, so gradual drift is caught), revenue decline, negative FCF, current ratio <1, unfavorable variance ≥10%. Thresholds are flags; checks that cannot run are listed with reasons, never silently passed | per check |

## Architecture

```
CSV/JSON ─▶ ingest.py        wide + long shapes, alias mapping, coverage
            ├─ statements.py P&L / balance sheet / cash flow
            ├─ runway.py     burn + runway, three bases
            ├─ variance.py   budget vs actual
            ├─ unit_economics.py  per-unit, CAC/LTV, break-even
            ├─ forecast.py   13-week rolling cash forecast
            ├─ alerts.py     threshold alerts + checks-not-run
            └─ report.py     analyze() assembly + Markdown
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** A figure whose
inputs are absent returns
`{"value": null, "available": false, "reason": "..."}` — the agent is
instructed (SYSTEM_PROMPT.md) to quote that reason, not fill the gap.

## LangChain tools

`cfofinance/langchain_tools.py`: `analyze_financials(path)`,
`runway_report(path, window)`, `cash_forecast_13_week(path, ...)`,
`finance_alerts(path)` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage,
naming the burn basis, restating forecast assumptions, calling
synthetic data synthetic, and refusing money movement / regulated
advice.

## Demo (real run on labeled synthetic data)

`python3 -m cfofinance demo` runs the full pipeline on
`examples/synthetic_financials.csv` — **generated sample data, not
Erik's or any real company's records** (parameters in
`examples/README.md`). Run 2026-12-24:

- 12 periods, 2025-07..2026-06, 32/33 canonical fields present
  (`budget_operating_cash_flow` missing)
- P&L totals: revenue **5,392,971.23**, gross profit 2,098,078.80
  (**38.90%** margin), operating income −107,744.16, net income
  **−254,144.16**. Latest month gross margin 35.3%, net −22,635.35
- Balance sheet 2026-06: cash **653,855.84**, current ratio 5.27,
  working capital 691,521.05, identity difference 0.00 (balanced)
- Cash flow totals: operating −428,144.16, FCF **−596,144.16**
- Burn (trailing 3mo): net cash **64,169.33/mo** → runway **10.19
  months**; operating basis 50,169.33/mo → 13.03 months; P&L basis
  22,169.33/mo → 29.49 months — the bases disagree, which is exactly
  why they are reported separately
- Budget variance (totals, all unfavorable): revenue −3.0%,
  cogs +5.34%, opex +6.38%
- Unit economics: gross profit/unit 36.96, CAC 379.59, LTV 7,941.93
  at the sample's stated 2.4% churn, LTV:CAC 20.92 — sample artifacts,
  quoted only to show the math runs
- Break-even (2026-06): 4,210.01 units / 399,951.33 revenue vs actual
  5,537 units / 526,008.87 → margin of safety 23.96%
- 13-week forecast (estimate, derived proxies): weekly inflow
  117,885.45 vs outflow 120,186.07 → ending cash **623,947.86**,
  never negative; ±10% inflow sensitivity 470,696.77 / 777,198.95.
  Note the forecast drains slower than the 64k/mo net-cash burn
  because the derived outflow proxy excludes capex, interest, tax and
  working-capital drag — stated in its assumptions, not hidden
- Alerts (3 warnings): low runway 10.19mo < 12, margin compression
  35.3% vs 39.5% six periods back (−4.2pp), negative FCF −67,635.35
  in 2026-06

## Testing

17 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
wide/long/JSON ingest + aliases + synthetic labeling + money parsing,
hand-checked P&L/balance-sheet/cash-flow math, net-income and FCF
unavailability gates, unbalanced-sheet detection, three burn bases +
not-burning runway, variance direction + separate budget file,
CAC/LTV churn gate, break-even incl. non-positive contribution,
13-week forecast explicit math/one-offs/derived-assumption labeling,
alerts firing + checks-not-run, every CLI subcommand + exit codes,
demo on synthetic examples, Markdown report, LangChain tools.

## Honest limits / gates

- **Real data gate:** Erik supplies the export. No QuickBooks/bank/
  Stripe connectors are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- Monthly granularity. The 13-week forecast is a planning model with
  stated assumptions, not a prediction; derived inflow/outflow are
  accrual proxies, not collections/payments schedules. No seasonality,
  receivables/payables timing, debt schedules or tax modeling.
- Runway assumes trailing burn continues; it ignores planned raises,
  maturities and working-capital swings (caveat printed in output).
- LTV is a geometric-churn approximation from a stated churn rate, not
  a cohort model. CAC quality is bounded by spend attribution in the
  export.
- Multi-currency exports must be normalized before ingest — currency
  is not detected or converted. Single-file, in-memory: right-sized
  for statement exports, not a warehouse.
- Computes and explains only: no money movement, bill pay, tax filing,
  or regulated accounting/tax/investment advice.

## License

MIT — see LICENSE.
