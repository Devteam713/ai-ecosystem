# Stocks & ETF Agent

Paper-only portfolio analytics over files **you supply**: allocation and
sector exposure, dividend yield and income projection, ETF expense-ratio
drag, DCA vs lump-sum backtest, Sharpe/volatility/beta, a rebalancing
paper trade list, and a FIFO tax-lot realized-gain **estimate**. Python
3.12, standard library only; no database, no network, original code.

**Hard limits, by design:**

- **PAPER ONLY.** No broker access, no account keys, no orders placed, ever.
  The rebalancing output is a paper trade list for you to review.
- **No live feed.** Every price, dividend and expense ratio comes from your
  file. Nothing here claims current market data.
- **No profit promises.** Backtests are arithmetic on the history you
  supplied; projections/horizon figures run on assumptions you state
  explicitly (dividend growth, gross return, risk-free rate) and are
  labeled estimates/hypotheticals. Past performance does not predict
  future results.
- **Tax figures are estimates, not tax advice** (see below).
- **Missing = unavailable.** A holding without dividend data makes the
  portfolio yield unavailable (known subtotal shown separately); no yield,
  expense ratio, sector, beta or Sharpe is ever invented.

The gate to real numbers is explicit: **Erik supplies holdings / price
history / transaction files** (broker export, spreadsheet, wherever). The
bundled examples are labeled synthetic everywhere they appear.

## Quick start

```bash
cd ~/workspace/stocks-etf-agent
python3 -m stocksetf demo                                        # labeled synthetic sample
python3 -m stocksetf analyze    holdings.csv                     # allocation+dividends+expenses
python3 -m stocksetf analyze    holdings.csv --years 20 --gross-return-pct 6
python3 -m stocksetf allocation holdings.csv
python3 -m stocksetf dividends  holdings.csv --years 5 --growth-pct 2
python3 -m stocksetf expenses   holdings.csv --years 20 --gross-return-pct 6
python3 -m stocksetf backtest   prices.csv --amount 12000 [--every 3] [--ticker CORE] [--fee-per-trade 0]
python3 -m stocksetf risk       prices.csv --benchmark bench.csv --risk-free-pct 4 --periods-per-year 12
python3 -m stocksetf rebalance  holdings.csv --targets CORE=50,ALPH=20,BETA=10,BOND=20
python3 -m stocksetf rebalance  holdings.csv --targets-file targets.csv
python3 -m stocksetf taxlots    transactions.csv                 # FIFO estimate, not tax advice
python3 -m stocksetf report     holdings.csv [--format json] [--out report.md]
python3 -m unittest discover -s tests -v                         # 17 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable figures are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr.

## Input files

- **Holdings** CSV/JSON: `ticker, shares, price` required; optional
  `sector, annual_dividend_per_share, expense_ratio_pct, asset_type`.
  `expense_ratio_pct` is in percent units (`0.03` = 0.03%/yr; use `0` for
  direct stocks if intended — blank means unknown, not zero). Aliases like
  `symbol/qty/close` auto-map; `--map price=last,ticker=sym` overrides.
- **Price history** CSV/JSON: `date, price` (optional `ticker` column for
  multi-ticker files, filtered with `--ticker`). Benchmark is the same
  shape in its own file.
- **Transactions** CSV/JSON: `date, ticker, action` (`buy`/`sell`),
  `shares, price_per_share`.
- **Targets**: `--targets TICKER=pct,...` or a CSV `ticker,target_pct` /
  JSON `{ticker: pct}`; must sum to 100% (include `CASH` if intended).
- A leading `# SYNTHETIC` comment labels a dataset synthetic in every
  output. Money parses `$1,200.50`; dates parse ISO plus `MM/DD/YYYY`.

## Architecture

```
holdings/prices/txns ─▶ ingest.py     aliases + --map, typed parsing,
                                      coverage, synthetic labeling
                        ├─ portfolio.py  allocation, sectors, dividend
                        │                yield/projection, expense drag
                        ├─ backtest.py   DCA vs lump-sum (paper)
                        ├─ risk.py       returns, volatility, Sharpe, beta
                        ├─ rebalance.py  paper trade list to targets
                        ├─ taxlots.py    FIFO realized-gain estimate
                        └─ report.py     analyze() + Markdown
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  5 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

## Definitions (and their limits)

| Figure | Definition | Needs / assumption |
|---|---|---|
| weight, sector exposure | shares×price ÷ total | supplied prices |
| dividend yield / income | Σ shares×annual DPS; income ÷ total value | DPS for **every** holding |
| income projection | income × (1+g)^(t−1) | `g` = your `--growth-pct` (default 0=flat); dividends can be cut — not promised |
| weighted expense ratio | Σ value×ER ÷ total; annual drag $ = Σ value×ER | ER for every holding (0 allowed, blank ≠ 0) |
| horizon drag | V(1+r)^n − V(1+r−e)^n | explicit `--years` **and** `--gross-return-pct`; hypothetical constant return, fee comparison only |
| DCA vs lump | lump buys at first price; DCA splits amount evenly over every Nth point; both valued at last price | supplied history; dividends/taxes/slippage/spread **not** modeled; optional explicit fee/trade |
| volatility | sample stdev of periodic returns × √(periods/year) | `--periods-per-year` states your data spacing (12 monthly, 252 daily) |
| Sharpe | (mean return − risk-free/periods) ÷ stdev × √(periods) | explicit `--risk-free-pct`; absent → unavailable |
| beta | cov(asset, benchmark) ÷ var(benchmark), date-aligned returns | supplied benchmark file; absent → unavailable |
| rebalance | target value − current value; shares at supplied price | paper only; unheld target ticker → dollars only, shares unavailable; tolerance skips small trades |
| FIFO gains | oldest lots consumed first; >365 days = "long" convention | **estimate, not tax advice**; no wash sales, splits/corporate actions, fees, specific-ID, or tax rates; overselling recorded lots is refused, not estimated |

## LangChain tools

`stocksetf/langchain_tools.py`: `analyze_portfolio(path, gross_return_pct,
years)`, `backtest_dca_vs_lump(path, amount, every, ticker)`,
`risk_report(path, benchmark_path, risk_free_pct, periods_per_year)`,
`rebalance(path, targets)`, `tax_lot_estimate(path)` — JSON strings,
wrapped with `@tool` when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) enforces paper-only,
no live-feed claims, no profit promises, unavailable-not-invented, tax
estimates labeled, and synthetic data called synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m stocksetf demo` — **generated sample data (seed 7), invented
tickers ALPH/BETA/CORE/BOND, not Erik's holdings and not real securities**
(see `examples/README.md`). Rerun 2026-12-24:

- Holdings total **36,000.00**: CORE 16,000 (44.44%), ALPH 10,000 (27.78%),
  BETA 5,000 (13.89%), BOND 5,000 (13.89%); sectors Broad Market 44.44%,
  Technology 27.78%, Healthcare 13.89%, Bonds 13.89%
- Dividends (supplied DPS): income **750.00/yr**, portfolio yield
  **2.0833%**; 5-yr projection at assumed 2%/yr growth: 750.00 → 811.82,
  cumulative 3,903.03 (assumption, not promised income)
- Expenses: weighted ratio **0.020278%**, annual drag **7.30**; 20-yr
  horizon at hypothetical 6%/yr gross: FV 115,456.88 before vs 115,015.94
  after expenses, cumulative drag **440.94** (0.3819% of gross FV)
- Backtest on 25 synthetic monthly prices (100.00 → 104.95), 12,000:
  lump-sum end **12,594.00** (+4.95%) vs DCA (480×25) end **11,889.78**
  (−0.9185%); DCA−lump **−704.22** on this invented series — sample
  arithmetic only, neither strategy is promised to win
- Risk (monthly, risk-free input 4%/yr): volatility **12.2085%** ann.,
  Sharpe **−0.0704**, beta vs synthetic benchmark **1.2965**
  (correlation 0.9341, benchmark vol 8.7964%)
- Rebalance paper plan to CORE 50/ALPH 20/BETA 10/BOND 20: buy CORE
  +2,000 (+25 sh), buy BOND +2,200 (+44 sh), sell ALPH −2,800 (−14 sh),
  sell BETA −1,400 (−28 sh) — paper only, no orders
- FIFO tax-lot **estimate**: sell 120 CORE @90 vs lots 100@60 (2023) +
  100@75 (2024) → realized gain estimate **3,300.00** (long 3,000.00 +
  short 300.00 by the >365-day convention); open lots ALPH 50@150,
  CORE 80@75. Not tax advice.

## Testing

17 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
ingest aliases/JSON/synthetic label + required-field and `--map` errors,
allocation/sector math, dividend yield/income/projection, expense annual +
horizon drag vs hand-computed formula and no-assumption refusal,
missing-data unavailability (dividend/expense/sector), DCA vs lump on a
known 100→50→100 series (lump 300 vs DCA 400 on 300) + fees, Sharpe/
volatility on known returns + missing risk-free/benchmark refusal, beta = 2
on an exactly-2× series, rebalance paper trades + target-sum validation +
unheld-ticker shares unavailable, FIFO gains (3,300 = 3,000 long + 300
short) + oversell refusal, every CLI subcommand + exit codes, demo on the
synthetic examples, Markdown report, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the files. No broker/market-data
  connector is built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials — and this agent
  stays paper-only regardless.
- Prices are as fresh as your file; stale prices give stale weights.
  Multi-currency holdings must be normalized before ingest.
- Backtest ignores dividends, taxes, slippage and spread; risk figures
  describe the supplied window only and don't predict future risk/return.
- Dividend/expense/sector figures are only as complete as your file;
  partial data yields unavailable portfolio figures, by design.
- Tax-lot output is an estimate for planning conversations, not a tax
  return input; confirm with a tax professional.
- Single-file, in-memory analysis; right-sized for personal portfolios
  and price histories, not a market-data warehouse.

## License

MIT — see LICENSE.
