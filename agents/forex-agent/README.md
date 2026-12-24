# Forex Agent

**PAPER ONLY** forex math on prices and rates **you supply**: pip value,
position sizing by account risk %, margin/leverage, spread and
swap/rollover cost modeling, session windows and overlaps (UTC),
currency-pair correlation from a supplied price file, and a paper trade
journal with P&L including spread + swap costs. Python 3.12, standard
library only; no network, no database, no connectors. Original code, no
vendor branding.

**No live feeds, no orders, no broker connection, no API keys, and no
profit promises.** Nothing here can place a trade or knows a current
price. The gate to real numbers is explicit: **Erik supplies the price,
conversion rate, spread and broker swap figures** (or a CSV/JSON price
file), and this computes on them. Bundled example data is labeled
synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/forex-agent
python3 -m forex demo                                    # labeled synthetic walk-through
python3 -m forex pip EURUSD --lots 0.2 --account USD
python3 -m forex pip USDJPY --account USD --price 150.00
python3 -m forex pip EURGBP --account USD --conversion 1.27   # acct per quote
python3 -m forex size EURUSD --balance 10000 --risk-pct 1 --stop-pips 50
python3 -m forex margin EURUSD --lots 1 --price 1.10 --leverage 100 --equity 10000
python3 -m forex spread EURUSD --lots 0.2 --spread-pips 1.2
python3 -m forex swap EURUSD --lots 0.2 --side long --swap-long-pips -0.5 \
    --nights 3 --wednesdays 1                            # triple-Wednesday on
python3 -m forex swap EURUSD --lots 0.2 --side long --swap-long-pips -0.5 \
    --open-date 2026-01-05 --close-date 2026-01-08       # counts nights/Weds
python3 -m forex sessions --at 14:30                     # UTC
python3 -m forex correlation examples/synthetic_prices.csv          # returns basis
python3 -m forex correlation prices.csv --basis price
python3 -m forex journal add EURUSD --side long --lots 0.2 --entry 1.1000 \
    --spread-pips 1.2 --swap-pips -0.5                   # paper only
python3 -m forex journal close 1 --exit 1.1050 --nights 2
python3 -m forex journal list --status open
python3 -m forex journal summary
python3 -m unittest discover -s tests -v                 # 17 tests
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error with a
clean `error: ...` on stderr. Journal defaults to `forex_journal.json`
in the working directory (`--file` to change).

## Architecture

```
forex/pairs.py        pip value, sizing, margin, spread, swap (+ date counting)
forex/sessions.py     fixed UTC session windows, overlaps, is-open check
forex/correlation.py  Pearson matrix from CSV/JSON price series
forex/journal.py      paper journal (JSON store), P&L incl. spread + swap
forex/cli.py          argparse subcommands, exit-code contract, demo
forex/langchain_tools.py  7 tools over the same modules (plain functions if
                      langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  Agent Learning Core feedback hook (AGENT="forex-agent")
```

## Conventions (stated because brokers differ)

- Pair `EURUSD`/`EUR/USD`: base EUR, quote USD, price = quote per base.
- **Pip size 0.01 for JPY pairs, 0.0001 otherwise.** Lot sizes in
  base-currency units: standard 100,000 / mini 10,000 / micro 1,000.
- `--conversion` = **account-currency units per 1 quote-currency unit**.
  Omitted, it is derived only when exact: 1.0 if account == quote,
  1/price if account == base. A cross (e.g. EURGBP in a USD account)
  without `--conversion` is a clean error — never guessed.
- **Swap input is signed pips per night per standard lot** (positive =
  credit, negative = debit), from your broker's table. Brokers quoting
  "points" (1 point = 0.1 pip on 5-digit pricing): divide by 10.
  Triple-Wednesday model: multiplier = nights + 2 × Wednesday
  rollovers (`--no-triple-wednesday` to disable; date mode counts
  Wednesdays in [open, close)).
- Spread cost = spread pips × pip value × lots, once per round trip;
  commission and slippage are excluded unless you fold them in.
- Sessions are **fixed UTC windows** — Sydney 21:00–06:00, Tokyo
  00:00–09:00, London 08:00–17:00, New York 13:00–22:00. Real edges
  shift with daylight saving and holidays; this is a planning model,
  not a live market-status feed.
- Correlation defaults to period-to-period **returns** (`--basis price`
  for raw levels). CSV: `date,EURUSD,GBPUSD,...`; JSON:
  `{"EURUSD": [...], ...}`. A `# SYNTHETIC` comment labels the file
  synthetic in output. Zero-variance/short series → `null`, not 0.
- Sizing rounds **down** to whole micro lots so rounding never exceeds
  the risk budget, and reports the actual risk at the rounded size.

## Demo (real run on labeled synthetic data, 2026-12-24)

`python3 -m forex demo` — **every price invented**, chosen round so the
math hand-checks; correlation runs on `examples/synthetic_prices.csv`
(generated, seed 42, 60 invented daily prices — see `examples/README.md`):

- EURUSD pip value, 1 standard lot, USD account: **$10.00/pip**
  (mini $1.00, micro $0.10)
- USDJPY at supplied 150.00, USD account: **$6.6667/pip**
  (1,000 JPY/pip ÷ 150)
- Sizing: $10,000 balance, 1% risk ($100), 50-pip stop →
  **0.20 standard lots** (20 micro lots, $100 actual risk at stop)
- Margin: 1 lot EURUSD at 1.10, 100:1 → **$1,100 required** on
  $110,000 notional; equity $10,000 → free margin **$8,900**,
  margin level **909.09%**
- Spread cost: 0.2 lots × 1.2 pips → **$2.40**
- Swap: 0.2 lots long at −0.5 pips/night, 3 nights incl. 1 Wednesday
  triple (multiplier 5) → **−$5.00**
- Sessions at 14:30 UTC: **London + New York open** (overlap
  13:00–17:00 UTC); Tokyo/Sydney closed
- Correlation (synthetic, returns): EURUSD/GBPUSD **0.7219**,
  EURUSD/USDJPY **−0.2485**, GBPUSD/USDJPY **−0.2805** — artifacts of
  the generated data, quoted only to show the math runs
- Paper journal demo: long 0.2 EURUSD 1.1000 → 1.1050 = +50 pips,
  gross **$100.00**, spread **$2.40**, swap (2 nights) **−$2.00**,
  net **$95.60** — hypothetical, at invented prices

## LangChain tools

`forex/langchain_tools.py`: `calculate_pip_value`, `position_size`,
`margin_requirements`, `swap_cost`, `session_status`,
`pair_correlation`, `journal_summary` — JSON strings, wrapped with
`@tool` when `langchain_core` is importable, plain functions otherwise
(absent in this environment; plain-function path is what tests cover).
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) enforces paper-only framing:
no claimed live prices, no profit promises, synthetic labeled synthetic.

## Learning

Wired into Agent Learning Core per `LEARNING.md` / `learning.py`
(`AGENT = "forex-agent"`): record task outcomes with
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`.
Feedback-driven adaptation only — not ML/neural training. Local fallback
state in `.learning/` (runtime, not shipped in the zip).

## Testing

17 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`,
all hand-checked: EURUSD pip $10 / mini / micro, USDJPY pip 0.01 and
$6.6667 at 150.00, cross-pair conversion required + supplied ($12.70),
sizing 0.20 lots and round-down (0.33 lots / $99), margin $1,100 /
free $8,900 / level 909.09%, spread $2.40, swap triple-Wednesday −$5.00
vs no-triple, date-mode Wednesday counting, session open checks +
London/New York overlap 13:00–17:00 UTC + Sydney midnight wrap,
correlation perfect +1 / anti −1 / zero-variance unavailable, CSV+JSON
matrix with synthetic labeling, journal P&L $95.60 incl. spread+swap,
short USDJPY P&L sign ($33.33), double-close refused, every CLI
subcommand + exit codes, demo synthetic labeling, LangChain tools as
plain functions.

## Honest limits / gates

- **Paper only.** No feed, broker, order routing or keys exist here;
  adding any of those is a separate, explicitly-approved step. Prices,
  conversion rates, spreads and swap figures are only as good as what
  you supply — stale or wrong inputs give confidently wrong outputs.
- Sizing states the loss **if** the stop fills at the stated pips;
  real stops slip and gap, especially over news/weekends. Margin math
  is the simple notional/leverage model — brokers use tiered leverage,
  weekend/news margin increases, and margin-call/stop-out levels that
  vary; verify yours before trusting a number.
- Swap tables change and vary by broker/account type; the
  triple-Wednesday day/time convention varies too. Session windows are
  fixed-UTC approximations (DST/holidays shift real edges).
- Correlation describes the supplied history window only; it changes
  over time, and price-level correlation of trending series misleads
  (returns basis is the default for that reason).
- Paper journal P&L assumes fills exactly at supplied entry/exit
  prices with modeled spread/swap only — no slippage, commission,
  partial fills or requotes. Past paper results do not predict real
  trading results. **Nothing here is financial advice.**

## License

MIT — see LICENSE.
