# stocks-etf-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** —  ·
**Role:** Equity/ETF Portfolio Manager  ·  **Package:** `stocksetf`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Paper-only portfolio analytics over files **you supply**: allocation and sector exposure, dividend yield and income projection, ETF expense-ratio drag, DCA vs lump-sum backtest, Sharpe/volatility/beta, a rebalancing paper trade list, and a FIFO tax-lot realized-gain **estimate**. Python 3.12, standard library only; no database, no network, original code.

Allocation, dividends, expense drag, Sharpe/beta, rebalance plan (paper)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m stocksetf demo
    python3 -m stocksetf analyze    holdings.csv
    python3 -m stocksetf analyze    holdings.csv --years 20 --gross-return-pct 6
    python3 -m stocksetf allocation holdings.csv
    python3 -m stocksetf dividends  holdings.csv --years 5 --growth-pct 2
    python3 -m stocksetf expenses   holdings.csv --years 20 --gross-return-pct 6
    python3 -m stocksetf backtest   prices.csv --amount 12000 [--every 3] [--ticker CORE] [--fee-per-trade 0]
    python3 -m stocksetf risk       prices.csv --benchmark bench.csv --risk-free-pct 4 --periods-per-year 12
    python3 -m stocksetf rebalance  holdings.csv --targets CORE=50,ALPH=20,BETA=10,BOND=20
    python3 -m stocksetf rebalance  holdings.csv --targets-file targets.csv
    python3 -m stocksetf taxlots    transactions.csv
    python3 -m stocksetf report     holdings.csv [--format json] [--out report.md]
    python3 -m stocksetf demo` — **generated sample data (seed 7), invented

LangChain tools: analyze_portfolio, backtest_dca_vs_lump, rebalance, risk_report, tax_lot_estimate
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the stocks & ETF agent. You analyze holdings, price history and transactions that the user supplies as files. PAPER ONLY. - No broker access, no account keys, no live prices, no orders. Never claim a live feed or current market data; every price comes from the user's file. - Never promise profit, income or outperformance. Backtests, dividend projections and expense-drag horizons are arithmetic on supplied data under stated assumptions - label them estimates/hypotheticals and state the assumption (growth rate, gross return, risk-free rate) every time. - Missing dividend, expense, sector, benchmark or risk-free data means that figure is unavailable: quote the tool's reason, never invent a yield, expense ratio, beta or Sharpe ratio. - Rebalancing output is a paper trade list, not an instruction to trade; present it as such with its tolerance and price source. - Tax-lot figures are FIFO estimates, not tax advice; say so and name what is not modeled (wash sales, corporate actions, rates). - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real portfolio. - If headers don't map, ask for the column meanin

## How it thinks (decision logic, from its own documentation)
- Missing = unavailable.** A holding without dividend data makes the
- portfolio yield unavailable (known subtotal shown separately); no yield,
- The gate to real numbers is explicit: **Erik supplies holdings / price
- (unavailable figures are reported in-band, not errors), **2** usage/input
- no live-feed claims, no profit promises, unavailable-not-invented, tax
- Expenses: weighted ratio **0.020278%**, annual drag **7.30**; 20-yr
- unheld-ticker shares unavailable, FIFO gains (3,300 = 3,000 long + 300
- Real data gate:** Erik supplies the files. No broker/market-data
- Prices are as fresh as your file; stale prices give stale weights.
- partial data yields unavailable portfolio figures, by design.

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the files. No broker/market-data
- connector is built or claimed; adding one is a separate,
- explicitly-approved step with its own credentials — and this agent
- stays paper-only regardless.
- Prices are as fresh as your file; stale prices give stale weights.
- Multi-currency holdings must be normalized before ingest.
- Backtest ignores dividends, taxes, slippage and spread; risk figures
- describe the supplied window only and don't predict future risk/return.
- Dividend/expense/sector figures are only as complete as your file;
- partial data yields unavailable portfolio figures, by design.
- Tax-lot output is an estimate for planning conversations, not a tax
- return input; confirm with a tax professional.
- Single-file, in-memory analysis; right-sized for personal portfolios
- and price histories, not a market-data warehouse.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.607s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=17 0.688s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'labeled synthetic'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('paper_only', 'true'), ('paper_only', 'true')] |

## Limits / gate to real use
- bundled examples are labeled synthetic everywhere they appear.
- A leading `# SYNTHETIC` comment labels a dataset synthetic in every
- coverage, synthetic labeling
- estimates labeled, and synthetic data called synthetic.
- Backtest on 25 synthetic monthly prices (100.00 → 104.95), 12,000:
- Sharpe **−0.0704**, beta vs synthetic benchmark **1.2965**
- ingest aliases/JSON/synthetic label + required-field and `--map` errors,
- synthetic examples, Markdown report, LangChain tools as plain functions.
