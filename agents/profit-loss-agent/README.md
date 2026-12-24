# Profit & Loss Agent

Granular P&L analysis over transactions **you supply** as CSV/JSON:
statement builder (revenue / COGS / opex / other income / other expense),
gross/operating/net margins, period comparison with variance drivers,
per-product/per-channel P&L breakdown, break-even, and labeled cash vs
accrual views. Coverage is reported first and every missing field is
marked **unavailable**, never invented. Python 3.12, standard library
only; no database, no connectors, no network. Original code, no vendor
branding.

Distinct from the CFO agent: the CFO lane is broad cash position, runway
and financing; this agent is the granular P&L itself — which lines, which
products/channels, what drove the change between periods, and where
break-even sits. Educational math only: not accounting or tax advice, and
never a profit promise.

The gate to real numbers is explicit: **Erik supplies a CSV/JSON export**
(from accounting software, a spreadsheet, a POS, wherever) and this
computes on it. Nothing here connects to QuickBooks/Stripe/banks or
claims to; the bundled example data is labeled synthetic everywhere it
appears.

## Quick start

```bash
cd ~/workspace/profit-loss-agent
python3 -m profitloss demo                                        # labeled synthetic sample
python3 -m profitloss build     path/to/transactions.csv          # P&L statement, all periods
python3 -m profitloss build     path/to/transactions.csv --period 2026-06
python3 -m profitloss build     path/to/transactions.csv --period 2026-Q2 --basis accrual
python3 -m profitloss compare   path/to/transactions.csv          # last two months + variance drivers
python3 -m profitloss compare   path/to/transactions.csv --a 2026-01 --b 2026-06
python3 -m profitloss breakdown path/to/transactions.csv --by product   # or --by channel
python3 -m profitloss breakeven path/to/transactions.csv          # derived inputs (assumptions stated)
python3 -m profitloss breakeven --price 50 --variable-cost 30 --fixed-costs 10000
python3 -m profitloss report    path/to/transactions.csv          # Markdown
python3 -m profitloss report    path/to/transactions.csv --format json --out report.json
# Odd headers / category labels? Map them explicitly:
python3 -m profitloss build odd.csv --map amount=total_usd,category=kind,date=when
python3 -m profitloss build odd.csv --category-map "Truck Payment=opex,Job Income=revenue"
python3 -m profitloss build ledger.csv --expenses-negative        # expenses stored as negatives
python3 -m unittest discover -s tests -v                          # 19 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable figures are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr.

## Architecture

```
CSV/JSON transactions ─▶ ingest.py     schema mapping (aliases + --map
                                       override), typed parsing, coverage
                         statement.py  category mapping (revenue/cogs/opex/
                                       other), period + cash/accrual
                                       filtering, statement + margins
                         ├─ compare.py    period variance drivers (sum
                         │                exactly to net-profit change)
                         ├─ breakdown.py  per-product/channel P&L with an
                         │                explicit unallocated bucket
                         ├─ breakeven.py  units + revenue, explicit or
                         │                derived inputs
                         └─ report.py     analyze() assembly + Markdown
cli.py              argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
which canonical fields were mapped, which are missing, parse-error counts,
the date range, the period and the basis view. A figure whose inputs are
absent returns `{"available": false, "reason": "..."}` — the agent is
instructed (SYSTEM_PROMPT.md) to quote that reason, not fill the gap.

## Schema and category mapping

Canonical fields: `date, amount, category, line_item, product, channel,
quantity, timing`. Auto-detection matches common aliases in priority order
(`type/account_type/...` → `category`; `account/description/...` →
`line_item`; `basis/accounting_method/...` → `timing`; full table in
`ingest.ALIASES`). Headers are normalized (case/space/hyphen-insensitive),
CSV comment lines starting with `#` are skipped (a `# SYNTHETIC` comment
labels the dataset as sample data in every output), delimiters are
sniffed, money parses `$1,200.50` and `(50)` negatives, dates parse ISO
plus common `MM/DD/YYYY`-style formats. JSON accepts a list of objects or
`{"records"|"data"|"rows"|"transactions": [...]}`. `--map field=column,...`
overrides detection; unknown fields/columns are clean errors naming the
actual columns.

Category values map to five P&L groups — `revenue`, `cogs`, `opex`,
`other_income`, `other_expense` — via the alias table in
`statement.CATEGORY_ALIASES` (common line names included: `Rent`,
`Payroll`, `Marketing` → opex; `Cost of Goods Sold`, `Materials` → cogs;
`Interest Income` → other_income; `Tax`, `Loan Interest` →
other_expense). The original label is kept as the line item.
`--category-map "Label=group,..."` overrides. **Unknown categories are not
forced into "other"**: their direction is unknown, so they are reported
as `unclassified` with totals and excluded from net profit, with a
warning naming them.

Sign convention, stated not guessed: `amount` is a magnitude within its
category (revenue 1000 adds revenue; opex 300 adds expense); a negative
amount is a reversal inside its category (refund, credit). Ledgers that
store expenses as negative numbers use `--expenses-negative`.

## Definitions (and their limits)

| Figure | Definition |
|---|---|
| gross profit / margin | revenue − COGS; profit / revenue |
| operating profit / margin | gross profit − opex; / revenue |
| net profit / margin | operating + other income − other expense; / revenue |
| line % of revenue | each line item and group as % of revenue (common-size) |
| variance drivers | per line item: income rise contributes +delta to net change, expense rise −delta; contributions sum exactly to the net-profit change (reconciliation reported) |
| segment P&L | revenue, COGS, gross profit/margin per product/channel; opex/other only where actually tagged |
| break-even units | fixed costs / (price − variable cost per unit); revenue = units × price |

- **Margins** are unavailable (not 0%) when revenue is 0 in the selected
  rows.
- **Breakdown allocation honesty:** untagged opex/other rows sit in an
  explicit `unallocated (no tag)` bucket instead of being spread by an
  invented allocation rule, so segment totals reconcile exactly to the
  statement. `profit_after_tagged_opex` is a contribution figure, not
  fully-loaded net profit, unless `fully_allocated` is true.
- **Cash vs accrual:** `--basis cash|accrual` includes only rows whose
  `timing` field tags that basis; excluded/untagged rows are counted and
  the view is labeled. It filters by the supplied tag — it does **not**
  convert between bases (that needs receivables/payables data). No timing
  field → the basis view is unavailable, never the same numbers relabeled.
- **Break-even inputs** are explicit when given, else derived with the
  assumption stated in output: price = revenue/quantity, variable cost =
  COGS/quantity (all COGS treated as variable), fixed = opex +
  other_expense − other_income (all opex treated as fixed) over the
  selected period. Price ≤ variable cost → no break-even exists, stated
  plainly. Break-even is arithmetic at stated inputs, not a forecast.

Periods: `--period YYYY-MM`, `YYYY-Qn` or `YYYY`; `compare` defaults to
the last two observed months and names them.

## LangChain tools

`profitloss/langchain_tools.py`: `profit_loss_statement(path, period="",
basis="all", mapping="", category_map="")`,
`compare_periods(path, period_a="", period_b="", basis="all", mapping="")`,
`breakdown_by(path, by="product", period="", basis="all", mapping="")`,
`break_even_analysis(path="", price=0.0, variable_cost=0.0,
fixed_costs=0.0, period="")` (an input left 0 is derived from the file) —
JSON strings, wrapped with `@tool` when `langchain_core` is importable,
plain functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`)
requires citing coverage/period/basis, naming unclassified categories,
labeling break-even assumptions, and calling synthetic data synthetic
every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m profitloss demo` runs the full pipeline on
`examples/synthetic_transactions.csv` — **generated sample data
(deterministic formulas), not Erik's or any real business's records** (see
`examples/README.md`). Rerun 2026-12-24:

- 90 rows, 2026-01-15..2026-06-28, all 8 canonical fields mapped;
  timing tags: 54 accrual, 36 cash
- Six-month statement: revenue **95,712.00**, COGS 43,713.60, gross
  profit **51,998.40 (54.33% margin)**, opex 46,248.58 (largest line
  Payroll 27,720.00), operating profit **5,749.82 (6.01%)**, other income
  945.00, other expense 930.00, net profit **5,764.82 (6.02%)**
- Compare 2026-06 vs 2026-05: net 1,021.10 → **1,852.50** (+831.40);
  top drivers Widget sales +1,008.00, Service Pack sales +960.00, Widget
  cost −554.40, Service Pack cost −336.00, Payroll −168.00; driver
  contributions sum to +831.40 exactly (reconciliation matches); net
  margin 6.20% → 10.05% (+3.85pp)
- By product: Widget revenue 51,072.00 (53.36% share, 45.00% gross
  margin), Service Pack 44,640.00 (46.64%, 65.00% gross margin); opex is
  untagged in the sample, so 46,248.58 sits in `unallocated (no tag)` and
  `fully_allocated` is false — segment profit is contribution only
- Break-even (derived, six-month scope): price/unit 60.27, variable
  cost/unit 27.53, contribution 32.74 (54.33%), fixed costs 46,233.58 →
  **1,411.95 units** (1,412 whole), break-even revenue **85,100.86** —
  sample-data arithmetic, quoted only to show the math runs
- Basis views (partial by construction in the sample): cash view 36 rows,
  net −18,513.58; accrual view 54 rows, net 24,278.40 — neither is a
  converted statement, each is only the rows tagged that basis

## Testing

19 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
CSV/JSON ingest + alias headers + synthetic labeling, `--map` /
`--category-map` overrides and their errors, money parsing, statement and
margin math on a hand-checked fixture, category aliases + unclassified
exclusion, expenses-negative ledgers, cash/accrual views, missing-field
unavailability (never invented), variance drivers summing to the net
change with driver signs, breakdown totals reconciling to the statement
(including the unallocated bucket), break-even explicit + derived math
and refusals, Markdown/JSON report, every CLI subcommand + exit codes,
demo on the synthetic example, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the export. No accounting/POS/bank
  connectors are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- The statement is only as complete as the export: missing expense
  categories, owner draws, depreciation policy, inventory adjustments and
  tax treatment are the source system's, reported as-is. This is not a
  GAAP statement and not accounting/tax advice.
- No balance sheet, no cash-flow statement, no receivables/payables —
  cash/accrual is a labeled tag filter, not a conversion. Broad cash
  position/runway belongs to the CFO agent.
- Amounts are row totals in one currency; multi-currency exports must be
  normalized before ingest — currency is not detected or converted.
- Break-even's derived mode treats all COGS as variable and all opex as
  fixed; semi-variable costs need explicit inputs. No price/volume
  sensitivity model beyond the stated formula.
- Single-file, in-memory analysis: right-sized for exports up to roughly
  hundreds of thousands of rows, not a warehouse.

## License

MIT — see LICENSE.
