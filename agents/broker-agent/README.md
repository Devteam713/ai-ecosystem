# Broker Agent

**PAPER ONLY.** Broker comparison, order-routing simulation, fee
reconciliation, and best-execution analysis over files **you supply**
(CSV/JSON). No broker connections, no orders placed, no API keys, no
network, no profit promises. Python 3.12, standard library only.
Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies the file** — a
broker-terms sheet he compiled, a tick export, a statement export,
paper fills. Nothing here fetches live quotes or terms, and missing
fields are reported **unavailable**, never invented. Bundled examples
are labeled synthetic everywhere they appear.

## Quick start

```bash
cd ~/workspace/broker-agent
python3 -m broker demo                                    # labeled synthetic sample
python3 -m broker scorecard  brokers.csv                  # weighted comparison
python3 -m broker scorecard  brokers.csv --weights commission=0.4,spread=0.3,account_fee=0.1,margin_rate=0.1,platform=0.1
python3 -m broker simulate   ticks.csv --side buy --qty 100 --type market --slippage-bps 5
python3 -m broker simulate   ticks.csv --type limit --limit-price 99.50
python3 -m broker simulate   ticks.csv --side sell --type stop --stop-price 98.50
python3 -m broker simulate   ticks.csv --orders orders.csv --max-fill-per-tick 30
python3 -m broker reconcile  statement.csv --tolerance 0.01
python3 -m broker bestexec   fills.csv                    # or simulate JSON output
python3 -m unittest discover -s tests -v                  # 19 tests
```

JSON on stdout. Exit codes: **0** ok (unavailable items are reported
in-band, not errors), **2** usage/input error with a clean
`error: ...` on stderr.

## Architecture

```
CSV/JSON you supply ─▶ ingest.py     aliases, typed parsing, coverage,
                                     # SYNTHETIC labeling
                       ├─ scorecard.py  weighted min-max broker scoring
                       ├─ routing.py    paper market/limit/stop fills
                       ├─ reconcile.py  expected vs charged fees
                       └─ bestexec.py   slippage vs arrival, fill rate
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  fleet feedback hook (AGENT="broker-agent")
```

## Inputs (canonical fields; common aliases auto-detected)

- **Scorecard:** `broker, commission_per_trade, spread_bps,
  account_fee_monthly, margin_rate_pct, platform_score`
  (`features_count` accepted in place of `platform_score`).
- **Ticks:** `timestamp, price` (or `bid`+`ask` → mid), optional
  `volume` (per-tick fill capacity). **Orders file:** `side, quantity,
  order_type, limit_price, stop_price, symbol`.
- **Statement:** `timestamp, description, expected_fee, charged_fee`,
  or `quantity` + `fee_per_unit` to compute expected.
- **Paper fills:** `side, quantity, filled_qty, arrival_price,
  fill_price`, optional `broker`, `latency_ms`. This tool's own
  `simulate` JSON output is also accepted by `bestexec`.

CSV comment lines starting with `#` are skipped; a `# SYNTHETIC`
comment (or `synthetic` in the filename) labels the dataset as sample
data in every output. Money parses `$1,200.50` and `(50)` negatives.
JSON accepts a list of objects or `{"records"|"data"|"rows"|...: [...]}`.

## Methods (and their limits)

- **Scorecard:** each criterion min-max normalized 0–100 across the
  supplied brokers (costs: lower better; platform/features: higher
  better; all-equal scores 100). Default weights: commission 0.25,
  spread 0.25, account fee 0.15, margin rate 0.15, platform 0.20 —
  override with `--weights`, renormalized to sum 1. A broker missing
  a criterion is scored on the rest with weights renormalized;
  `weight_coverage` and `missing_criteria` say exactly what was
  absent. Scores compare **only the supplied set** — adding a broker
  rescales everyone — and are **not a recommendation**. Terms are
  whatever you typed; this does not verify them against any broker.
- **Routing simulation (paper):** market fills from the first tick;
  limit buy fills when tick ≤ limit (sell ≥), at tick price moved by
  the slippage model but never worse than the limit; stop triggers on
  crossing, then fills like market (`stop_limit` also supported).
  Slippage is a flat bps model applied against you (`--slippage-bps`).
  Partial fills: per-tick capacity is the tick `volume` when present,
  capped by `--max-fill-per-tick`. Multiple orders are simulated
  independently against the same ticks — no queue interaction, no
  market impact, no fees unless you model them elsewhere. A simulated
  fill is not a real fill and not a prediction.
- **Reconciliation:** difference = charged − expected per row; flagged
  when |difference| > tolerance (default 0.01). Rows missing either
  side are `unavailable`, not flagged. A flag means the supplied
  numbers disagree — taxes, pass-through fees, or a wrong expected
  value can explain it; it does not by itself prove an overcharge.
- **Best execution (paper fills):** slippage vs arrival in bps, signed
  as cost (positive = worse than arrival, negative = price
  improvement), quantity-weighted average, mean/median/worst/best,
  % price-improved, total slippage cost, fill rate, per-broker
  breakdown when `broker` is supplied, and latency mean/median/p95
  **only** when `latency_ms` is supplied. Slippage vs arrival is one
  best-execution input, not a complete assessment.

## LangChain tools

`broker/langchain_tools.py`: `broker_scorecard(path, weights="")`,
`simulate_order(path, side, qty, order_type, limit_price, stop_price,
slippage_bps, max_fill_per_tick)`, `reconcile_fees(path, tolerance)`,
`best_execution(path)` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) enforces paper-only,
coverage-first, unavailable-never-invented, and synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m broker demo` — **invented sample data** (fictional
Alpha/Beta/Gamma Example brokers, invented ticks/statement/fills; see
`examples/README.md`). Run 2026-12-24:

- Scorecard: **Beta Example 75.0** > Alpha Example 62.5 > Gamma
  Example 23.47. Gamma omitted `margin_rate_pct` → unavailable,
  `weight_coverage` 0.85, scored on the remaining criteria.
- Simulation (5 bps slippage model, ticks 100.00 → 98.40 → 99.60):
  market buy 100 filled at **100.05** (+5.0 bps vs arrival); limit buy
  @99.50 filled tick 2 at **99.4497** (−55.03 bps, price improvement
  vs arrival); stop sell @98.50 triggered tick 4, filled **98.3508**.
- Reconciliation: 4 rows compared, 1 unavailable, **2 discrepancies**;
  expected 10.90 vs charged 22.90, difference **+12.00** (largest:
  +10.00 monthly account fee).
- Best execution: fill rate **84.4444%** (380/450), qty-weighted
  slippage **−0.4737 bps**, total slippage cost **4.60**, 33.33%
  price-improved, latency mean 177.5 ms / median 160 / p95 300
  (synthetic latencies, supplied in the sample file).

## Testing

19 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`,
hand-checked fixtures: scorecard ranking math (75.0/62.5/23.47),
missing-criterion renormalization, custom weights flipping the
ranking, no-fields broker unavailable; market slippage math, limit
fill/no-fill, limit cap under slippage, stop trigger/no-trigger,
partial fills by per-tick cap and by tick volume; reconciliation
discrepancies/totals, quantity×rate expected, tolerance; best-exec
weighted bps/cost/fill-rate/latency stats and latency-unavailable;
every CLI subcommand + exit codes, demo synthetic labeling,
simulate-JSON → bestexec chaining, JSON ingest + money parsing,
LangChain tools as plain functions.

## Honest limits / gates

- **Paper only, permanently, as built:** no broker/API connection, no
  order placement, no credentials anywhere in this codebase. Adding
  a live broker integration would be a separate, explicitly approved
  project with its own keys, limits, and audit — not a flag here.
- **Real data gate:** Erik supplies the files. Broker terms, spreads,
  and statements are taken as typed/exported; nothing is verified
  against a broker, and stale terms produce stale rankings.
- Scorecard normalization is relative to the supplied set and weights
  are a stated preference, not an objective "best broker."
- Fill model is deliberately simple: flat bps slippage, tick-price
  fills, optional volume/cap partials. No order book, queue position,
  auctions, halts, corporate actions, taxes, or regulatory fees.
- Single-file, in-memory analysis; right-sized for exports, not a
  trading system or a compliance best-execution review.

## License

MIT — see LICENSE.
