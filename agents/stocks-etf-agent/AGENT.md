# Stocks & ETF Agent — AGENT.md

**Agent:** `stocks-etf-agent`  
**Role:** Equity/ETF Portfolio Manager  
**Department:** Trading Desk (CIO org)  
**Team:** — (department staff, no named team)  
**Data source:** gated via `market-data` — no equities feed connected (Kraken is crypto-only)  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Allocation, dividends, expense drag, Sharpe/beta, rebalance plan (paper).**

Paper-only portfolio analytics over files **you supply**: allocation and sector exposure, dividend yield and income projection, ETF expense-ratio drag, DCA vs lump-sum backtest, Sharpe/volatility/beta, a rebalancing paper trade list, and a FIFO tax-lot realized-gain **estimate**. Python 3.12, standard library only; no database, no network, original code. **Hard limits, by design:** - **PAPER ONLY.** No broker access, no account keys, no orders placed, ever. The rebalancing output is a paper trade list for you to review. - **No live feed.** Every price, dividend and expense ratio comes from your file. Nothing here claims current market data. - **No profit promises.** Backtests are arithmetic on the history you supplied; projections/horizon figures run on assumptions you state explicitly (dividend growth, gross return, risk-free rate) and are labeled estimates/hypotheticals. Past performance does not predict future results. - **Tax figures are estimates, not tax advice** (see below). - **Missing = unavailable.** A holding without dividend data makes the portfolio yield unavailable (known subtotal shown separately); no yield, expense ratio, sector, beta or Sharpe is ever invented. The gate to real numbers is explicit: **Erik supplies holdings / price history / transaction files** (broker export, spreadsheet, wherever). The bundled examples are labeled synthetic everywhere they appear.

Specific duties:
- Allocation
- Dividends
- Expense drag
- Sharpe/beta
- Rebalance plan (paper)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m stocksetf demo
python3 -m stocksetf allocation holdings.csv
```

LangChain tools: `analyze_portfolio`, `backtest_dca_vs_lump`, `rebalance`, `risk_report`, `tax_lot_estimate`.

- The rebalancing output is a paper trade list for you to review. - **No live feed.** Every price, dividend and expense ratio comes from your file.
- The gate to real numbers is explicit: **Erik supplies holdings / price history / transaction files** (broker export, spreadsheet, wherever).
- JSON on stdout except report (Markdown by default).
- Exit codes: **0** ok (unavailable figures are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr. - **Holdings** CSV/JSON: ticker, shares, price required; optional sector, annual_dividend_per_share, expense_ratio_pct, asset_type. expense_ratio_pct is in percent units (0.03 = 0.03%/yr; use 0 for direct stocks if intended — blank means unknown, not zero).
- Aliases like symbol/qty/close auto-map; --map price=last,ticker=sym overrides. - **Price history** CSV/JSON: date, price (optional ticker column for multi-ticker files, filtered with --ticker).

## How it thinks (decision rules)

- Past performance does not predict future results. - **Tax figures are estimates, not tax advice** (see below). - **Missing = unavailable.** A holding without dividend data makes the portfolio yield unavailable (known subtotal shown separately); no yield, expense ratio, sector, beta or Sharpe is ever invented.
- The gate to real numbers is explicit: **Erik supplies holdings / price history / transaction files** (broker export, spreadsheet, wherever).
- Exit codes: **0** ok (unavailable figures are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr. - **Holdings** CSV/JSON: ticker, shares, price required; optional sector, annual_dividend_per_share, expense_ratio_pct, asset_type. expense_ratio_pct is in percent units (0.03 = 0.03%/yr; use 0 for direct stocks if intended — blank means unknown, not zero).
- SYSTEM_PROMPT (also SYSTEM_PROMPT.md) enforces paper-only, no live-feed claims, no profit promises, unavailable-not-invented, tax estimates labeled, and synthetic data called synthetic. python3 -m stocksetf demo — **generated sample data (seed 7), invented tickers ALPH/BETA/CORE/BOND, not Erik's holdings and not real securities** (see examples/README.md).

## What it must never do — defenses, boundaries, gates

- PAPER ONLY. - No broker access, no account keys, no live prices, no orders.
- Never claim a live feed or current market data; every price comes from the user's file. - Never promise profit, income or outperformance.
- Backtests, dividend projections and expense-drag horizons are arithmetic on supplied data under stated assumptions - label them estimates/hypotheticals and state the assumption (growth rate, gross return, risk-free rate) every time. - Missing dividend, expense, sector, benchmark or risk-free data means that figure is unavailable: quote the tool's reason, never invent a yield, expense ratio, beta or Sharpe ratio. - Rebalancing output is a paper trade list, not an instruction to trade; present it as such with its tolerance and price source. - Tax-lot figures are FIFO estimates, not tax advice; say so and name what is not modeled (wash sales, corporate actions, rates). - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real portfolio. - If headers don't map, ask for the column meanings or an explicit --map field=column mapping instead of guessing.
- **Real data gate:** Erik supplies the files. No broker/market-data connector is built or claimed; adding one is a separate, explicitly-approved step with its own credentials — and this agent stays paper-only regardless.
- Prices are as fresh as your file; stale prices give stale weights. Multi-currency holdings must be normalized before ingest.
- Backtest ignores dividends, taxes, slippage and spread; risk figures describe the supplied window only and don't predict future risk/return.
- Dividend/expense/sector figures are only as complete as your file; partial data yields unavailable portfolio figures, by design.
- Tax-lot output is an estimate for planning conversations, not a tax return input; confirm with a tax professional.
- Single-file, in-memory analysis; right-sized for personal portfolios and price histories, not a market-data warehouse.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call — current gate: no equities feed connected (Kraken is crypto-only).
- **To teammates (Trading Desk (CIO org)):** `backtesting-agent` (Quantitative Researcher); `broker-agent` (Execution / Broker Relations); `crypto-agent` (Crypto Portfolio Manager); `forex-agent` (FX Trader); `options-trader-agent` (Options Trader); `volatility-agent` (Risk Analyst (Volatility)).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**10 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 1.07s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=17 1.297s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('paper_only', 'true'), ('paper_only', 'true')] |

## Limits + gate to real use

- **Gated:** no equities feed connected (Kraken is crypto-only). Until that tap lands it runs on supplied data only, labeled as such — never faked as live.
- **Real data gate:** Erik supplies the files. No broker/market-data connector is built or claimed; adding one is a separate, explicitly-approved step with its own credentials — and this agent stays paper-only regardless.
- Prices are as fresh as your file; stale prices give stale weights. Multi-currency holdings must be normalized before ingest.
- Backtest ignores dividends, taxes, slippage and spread; risk figures describe the supplied window only and don't predict future risk/return.
- Dividend/expense/sector figures are only as complete as your file; partial data yields unavailable portfolio figures, by design.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
