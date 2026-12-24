# Crypto Agent

**Paper-only** crypto portfolio math over files **you supply**: portfolio
tracker (allocation, FIFO + average cost basis, realized/unrealized
P&L), DCA planner + backtest with fees/slippage, volatility/drawdown
stats, and a rebalancing paper trade list. Python 3.12, standard
library only; no network, no connectors, no database. Original code,
no vendor branding.

## Safety contract (read first)

- **No wallet or exchange access. No keys. Nothing is ever bought or
  sold.** There is no code path that could execute a trade.
- **Never give this tool a seed phrase, private key, API key/secret,
  password, or keystore.** It refuses secret-shaped input before
  parsing (private-key blocks, `xprv…`, 64-hex keys, secret-named
  columns, 12/15/18/21/24-word mnemonic-shaped cells, labeled secrets)
  and never echoes the value. Note a 64-hex transaction hash is also
  refused — it isn't needed here. If you ever shared a real secret
  anywhere, treat it as compromised and move funds with a fresh wallet.
- **Prices are user-supplied only** (file or `ASSET=price` argument).
  No live feed is used or claimed; stale prices give stale values.
- **No profit promises.** Backtests describe the supplied history;
  DCA spreads entry timing and does not protect against loss. Past
  performance does not guarantee future results. This is not financial
  or tax advice (selling may have tax consequences).
- Missing input = **unavailable** with a reason, never invented: no
  price for a held asset → its value, allocation, total value and
  unrealized P&L are unavailable (priced subtotal still shown).
- The gate to real numbers is explicit: **Erik supplies a transactions/
  holdings export and current prices** (e.g. an exchange CSV export
  with the secret columns — there shouldn't be any — removed).

## Quick start

```bash
cd ~/workspace/crypto-agent
python3 -m cryptoagent demo    # labeled synthetic sample, all features

# Portfolio: transactions (date,asset,side,quantity,price,fee) or
# holdings (asset,quantity,avg_cost|cost_basis), CSV or JSON
python3 -m cryptoagent portfolio tx.csv --prices prices.csv
python3 -m cryptoagent portfolio tx.csv --price BTC=65000,ETH=3200
python3 -m cryptoagent report    tx.csv --price BTC=65000,ETH=3200   # Markdown

# DCA plan (units only at a user-supplied assumed price) + backtest
python3 -m cryptoagent dca-plan --amount 100 --periods 12 --fee-pct 0.5 \
    --slippage-pct 0.1 --assumed-price 65000
python3 -m cryptoagent dca-backtest history.csv --amount 100 --asset BTC \
    --every 1 --fee-pct 0.5 --slippage-pct 0.1

# Volatility / drawdown of a supplied series (date,price[,asset])
python3 -m cryptoagent stats history.csv --asset BTC --periods-per-year 52

# Rebalance: paper trade list to target weights (sum to 100, or 1.0)
python3 -m cryptoagent rebalance tx.csv --prices prices.csv \
    --targets BTC=60,ETH=30,SOL=10 --fee-pct 0.5
python3 -m cryptoagent rebalance --values BTC=8000,ETH=2000 \
    --targets BTC=60,ETH=40 --fee-pct 0.5

python3 -m unittest discover -s tests -v    # 15 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes:
**0** ok (unavailable values reported in-band), **2** usage/input
error — including refused secret-shaped input — with a clean
`error: ...` on stderr that never echoes a secret.

## Architecture

```
CSV/JSON you supply ─▶ safety.py    refuse secret-shaped input first
                       ingest.py    alias mapping, typed parsing, coverage
                       ├─ portfolio.py  FIFO lots + average-cost pool,
                       │                allocation, realized/unrealized
                       ├─ dca.py        plan + backtest (fees/slippage)
                       ├─ stats.py      log-return vol, max drawdown
                       └─ rebalance.py  target weights → paper trades
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  5 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
report.py         Markdown portfolio report
```

## Input formats and math definitions

- **Transactions**: `date, asset, side (buy/sell), quantity, price,
  fee` (aliases: symbol/ticker, type/action, qty/amount, close,
  commission…; `BTC/USD` → `BTC`). JSON: list of objects or
  `{"transactions"|"records"|...: [...]}`. Buy cost includes fee;
  sell proceeds are net of fee. **FIFO** consumes oldest lots first;
  **average** keeps a running weighted unit cost (unchanged by sells).
  Both realized P&Ls are reported side by side. No fee column → fees
  assumed 0 and flagged. No complete dates → FIFO order is file order,
  flagged. Selling more than held is a clean error (shorts/margin not
  modeled); transfers/deposits/rewards must be entered as a buy at
  their cost basis to be tracked.
- **Holdings snapshot**: `asset, quantity, avg_cost` (or `cost_basis`).
  Average basis + unrealized P&L when priced; FIFO and realized P&L
  are unavailable (no lot/sell history) — stated, not faked.
- **Prices**: `asset,price` CSV/JSON (last row per asset wins), a
  `{"BTC": 65000}` JSON map, or `--price BTC=65000,...` (wins over file).
- **Allocation %** = asset value / total value, only when every held
  asset has a supplied price; sums to 100 (±rounding).
- **DCA plan**: contributions, estimated fees, net invested; units
  only at an assumed user price with slippage applied to it.
- **DCA backtest**: buys `amount` every N rows; fee deducted from each
  buy, slippage raises the effective price. Reports units, average
  cost, final value/P&L at the last supplied price, plus a lump-sum
  comparison (same total at the first price, same costs).
- **Stats**: total return, CAGR (dated series), mean/best/worst period
  return, volatility = population stdev of log returns per period;
  annualized only with explicit `--periods-per-year`; Sharpe only with
  that plus a user-supplied risk-free rate. Max drawdown with peak/
  trough prices and dates; current drawdown from peak.
- **Rebalance**: target value = total × target %; delta USD/quantity,
  buy/sell/hold, estimated fee per trade. Deltas sum to ~0 before fees
  (fees/`--min-trade-usd` skips leave a stated residual). A held asset
  absent from targets gets target 0% — stated on its row. A target
  asset with no supplied price gets a USD delta and unavailable
  quantity.

## LangChain tools

`cryptoagent/langchain_tools.py`: `portfolio_summary(path, prices="")`,
`plan_dca(amount, periods, fee_pct, slippage_pct, assumed_price)`,
`backtest_dca(path, amount, asset, fee_pct, slippage_pct)`,
`price_stats(path, asset, periods_per_year)`,
`rebalance_plan(values, targets, prices, fee_pct)` — JSON strings,
wrapped with `@tool` when `langchain_core` is importable, plain
functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids
requesting/accepting secrets, claiming live prices, and promising
profit, and requires unavailable-with-reason and synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m cryptoagent demo` — **generated sample data with invented
prices (history seed 42), not Erik's holdings and not market quotes**
(see `examples/README.md`). Rerun 2026-12-24:

- Portfolio: 6 fake trades → BTC 0.15 / ETH 3.0 / SOL 20; at invented
  prices (65,000 / 3,200 / 180) total value **22,950.00**, allocation
  **42.48% / 41.83% / 15.69%**
- Realized P&L on the fake BTC sell: **FIFO 493.50** vs **average
  743.75** (the methods genuinely differ — both shown); unrealized
  FIFO **3,536.30**, average **3,286.05**
- DCA plan example: 100 × 12 = 1,200 contributed, est. fees 6.00 at
  0.5%, ≈0.01835088 units *if* every buy hit the assumed 65,000
- DCA backtest on the fake 52-week series: 5,200 contributed, fees
  26.00, 0.08808525 units, final value **4,865.99 (−334.01, −6.42%)**
  vs lump-sum 4,758.93 — the sample loses money; that's the point of
  honest backtests
- Stats on that series: total return −7.93%, weekly vol 3.62%
  (annualized 26.08% at 52/yr), max drawdown **24.39%**
  (68,089.23 on 2026-07-27 → 51,483.31 on 2026-10-26)
- Rebalance to 60/30/10: buy BTC +4,020.00, sell ETH −2,715.00, sell
  SOL −1,305.00; deltas sum **0.00**, est. fees 40.20 at 0.5% —
  paper list only, nothing executed

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
FIFO realized/basis and average-cost realized/basis on hand-checked
fixtures (fees included), allocation sums to 100, unrealized P&L,
missing-price unavailability, holdings-snapshot FIFO/realized
unavailable, oversell and unsupported-side errors, JSON ingest +
synthetic labeling, DCA plan fees/units + no-price unavailability,
DCA backtest shares/fees/slippage + lump-sum basis, max drawdown
50% fixture + annualized-vol gating, rebalance deltas sum ~0 + fees +
fraction targets + absent-asset target-0, secret-shaped input refused
(private-key column, mnemonic cell, 64-hex, CLI arg) and never echoed,
every CLI subcommand + exit codes, demo on the synthetic examples,
LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the export + prices. No exchange/
  wallet/price-feed connectors are built or claimed; adding one is a
  separate, explicitly-approved step — and it still must never take
  seed/private-key custody.
- Single quote currency (assumed USD): pair suffixes are stripped, no
  FX conversion. Stablecoins are just assets needing a supplied price.
- No tax-lot reporting (specific ID, wash sales, holding periods),
  no staking/yield/airdrop accounting, no margin/shorts/derivatives,
  no order-book depth — slippage is a flat user assumption.
- Cost-basis methods are accounting views, not tax filings; which
  method applies is a tax question for a professional.
- Backtests ignore taxes, spreads beyond the slippage assumption,
  exchange outages, and survivorship — they describe the file you
  gave it, nothing more.
- Single-file, in-memory: right-sized for personal exports.

## License

MIT — see LICENSE.
