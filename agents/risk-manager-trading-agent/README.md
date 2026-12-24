# Risk Manager Trading Agent

Trading risk checks over a book **you supply**: portfolio heat (total
open risk % of equity), position correlation from supplied return
series, drawdown-limit tracking on a supplied equity curve,
daily/weekly loss-limit checks on supplied P&L, and a **paper
kill-switch rules engine** that flags breaches and halts *simulated*
entries. Python 3.12, standard library only; no database, no
connectors, no network, no broker. Original code. Team 5 (Trading
Research) of Erik's agent fleet.

**Paper/education only — executes nothing.** The kill-switch places no
orders, closes no positions, and enforces nothing at any broker; it
returns flags. Nothing here is investment advice or a profit promise,
and passing every check is not a safety guarantee. The gate to real
numbers is explicit: **Erik supplies the book** (positions/returns/
equity/P&L export) and this checks it. The bundled example book is
labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/risk-manager-trading-agent
python3 -m riskmanager demo                              # labeled synthetic book
python3 -m riskmanager analyze book.json                 # heat+corr+DD+losses+kill-switch
python3 -m riskmanager heat positions.csv --equity 50000 # symbol,side,entry,stop,qty
python3 -m riskmanager correlation returns.csv           # wide: date,AAA,BBB,CCC
python3 -m riskmanager drawdown equity.csv --limit-pct 10
python3 -m riskmanager losses pnl.csv --equity 50000 --daily-limit-pct 2 --weekly-limit-pct 5
python3 -m riskmanager report book.json                  # Markdown (--format json, --out)
python3 -m unittest discover -s tests -v                 # 12 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable checks reported in-band), **2** usage/input error.

## Architecture

```
book JSON / CSVs ─▶ ingest.py  book, positions, wide returns, equity/P&L series
                    risk.py    heat, Pearson correlation, drawdown,
                               daily/weekly loss limits, kill_switch(),
                               analyze() assembly
                    report.py  Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  2 tools (plain functions if langchain_core absent)
learning.py       Agent Learning Core feedback hook (see LEARNING.md)
```

Design invariant: **coverage before conclusions; undefined risk is
flagged, never assumed.** A position without a stop has *undefined*
risk: it is excluded from heat, named in
`positions_with_undefined_risk`, heat is labeled a **lower bound**, and
the kill-switch breaches on it. Absent equity/returns/curve/P&L make
the affected check `{"available": false, "reason": ...}`.

## Input schema

Book JSON (all parts optional, absent = unavailable):

```json
{
  "equity": 50000,
  "positions": [{"symbol": "AAA", "side": "long", "entry": 120, "stop": 114, "qty": 150}],
  "returns": {"AAA": [0.01, -0.02], "BBB": [0.008, -0.015]},
  "equity_curve": [{"date": "2026-01-05", "equity": 50120.5}],
  "pnl": [{"date": "2026-01-05", "pnl": 120.5}],
  "limits": {"max_heat_pct": 6.0}
}
```

`"_synthetic": true` labels sample data. CSV subcommands take
positions (`symbol,side,entry,stop,qty`), wide returns
(`date,SYM1,SYM2,...` decimal returns), `date,equity`, `date,pnl`;
`# SYNTHETIC` comments label sample CSVs.

## Rules and defaults (all overridable via `limits`)

| Rule | Default | Basis |
|---|---|---|
| `max_heat_pct` | 6.0% | Σ\|entry−stop\|·qty / supplied equity |
| `max_single_position_risk_pct` | 2.0% | largest position risk / equity |
| `all_positions_have_stops` | required | stopless = undefined risk = breach |
| `max_positions` | 10 | supplied position count |
| `max_avg_correlation` / `max_pair_correlation` | 0.70 / 0.90 | Pearson on supplied returns, pairwise-complete |
| `max_drawdown_pct` | 10.0% | current peak-to-trough on supplied equity curve |
| `daily_loss_limit_pct` / `weekly_loss_limit_pct` | 2.0% / 5.0% | latest day / ISO-week P&L vs supplied equity |

Any breach → `halt_simulated_entries: true` with the breached rules and
details listed. Worst-period breaches are also reported in the
loss-limit section even when the latest period is clean.

Honest caveats baked into output:

- Heat assumes stops fill at the stop price — gaps/slippage make real
  loss larger; heat is a planning number, not a worst case.
- Correlation is historical co-movement of the supplied window;
  correlations rise in stress exactly when diversification is wanted.
- Limits are the user's configured thresholds; defaults are starting
  points, not advice. Passing checks ≠ safe.

## LangChain tools

`riskmanager/langchain_tools.py`: `analyze_supplied_book(path)`,
`heat_from_positions_csv(path, equity)` — JSON strings, `@tool`-wrapped
when `langchain_core` is importable. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) requires stating the kill-switch executes nothing
whenever it triggers, and calling synthetic data synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m riskmanager demo` on `examples/synthetic_book.json` —
**generated example book (seed 3), not Erik's positions**: 4 invented
positions (DDD deliberately stopless), correlated AAA/BBB returns, a
40-point equity curve ending in drawdown, tight `max_heat_pct: 3.0`.
Rerun 2026-12-24:

- Equity supplied 48,300.34; heat **4.1408%** ($2,000 open risk, lower
  bound — DDD undefined)
- Correlation: average pairwise **0.3704**, max pair **0.8836** (AAA/BBB)
- Drawdown: max = current **10.52%** (limit 10% → breach)
- Losses: worst day −$851.85 (−1.76%, inside 2% daily limit); worst
  week −$2,408.30 (−4.99%, inside 5% weekly limit); latest periods clean
- Kill-switch: **HALT SIMULATED ENTRIES** — breaches `max_heat_pct`,
  `all_positions_have_stops`, `max_drawdown_pct`. Paper only; nothing
  was executed anywhere.

## Testing

12 tests, `python3 -m unittest discover -s tests`: heat math,
stopless undefined-risk/lower-bound, heat unavailable without equity,
Pearson perfect/inverse correlation, drawdown + limit breach,
daily/weekly loss limits, kill-switch fires + paper-only labeling,
kill-switch quiet within limits, missing book parts unavailable, CSV
ingest + synthetic label + book-format errors, CLI demo/exit codes,
LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the book export. No broker/exchange
  connector is built or claimed; live enforcement would be a separate,
  explicitly-approved step — this agent will never place or close orders.
- **Paper/education only:** flags and simulated halts; no advice, no
  profit promises.
- No margin/liquidation modeling, no options Greeks, no intraday
  stop-fill simulation; returns alignment is by supplied order/date.

## License

MIT — see LICENSE.
