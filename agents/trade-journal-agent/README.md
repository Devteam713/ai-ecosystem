# Trade Journal Agent

Analytics over a trade journal **you supply** (CSV/JSON): import with
coverage reporting, a published mistake-tag taxonomy, rule-adherence
scoring, performance by setup / mistake tag / weekday / month / symbol,
cumulative-P&L equity curve, expectancy, win rate and profit factor.
Python 3.12, standard library only; no database, no connectors, no
network. **Distinct from the trading desks**: this agent analyzes a
supplied journal only — it places no trades, runs no strategies, and
has no broker or market feed. Original code. Team 5 (Trading Research)
of Erik's agent fleet.

**Paper/education only.** Nothing here is investment advice or a profit
promise; journal statistics describe the supplied sample and do not
predict future results. The gate to real numbers is explicit: **Erik
supplies the journal export** and this analyzes it. The bundled example
journal is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/trade-journal-agent
python3 -m tradejournal demo                             # labeled synthetic journal
python3 -m tradejournal analyze  journal.csv             # everything, JSON
python3 -m tradejournal by-setup journal.csv
python3 -m tradejournal mistakes journal.csv             # by-tag stats + taxonomy
python3 -m tradejournal equity   journal.csv             # curve + expectancy
python3 -m tradejournal report   journal.csv             # Markdown (--format json, --out)
python3 -m tradejournal taxonomy                         # published tag taxonomy
python3 -m unittest discover -s tests -v                 # 11 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable metrics reported in-band), **2** usage/input error.

## Architecture

```
journal CSV/JSON ─▶ journal.py  ingest (aliases, P&L or derived P&L,
                                tag normalization), stats, adherence,
                                group performance, equity curve
                    report.py   Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  2 tools (plain functions if langchain_core absent)
learning.py       Agent Learning Core feedback hook (see LEARNING.md)
```

Design invariant: **coverage before conclusions.** Results carry trades
imported, rows skipped (no usable P&L) and why, date range,
mapped/missing fields, P&L source (`journal` vs
`derived_from_entry_exit_qty_side`), unmapped tags kept as-is, and the
synthetic label. Missing adherence/setup/tag fields make those sections
unavailable or empty — never invented. Groups under 30 trades are
flagged `small_sample`.

## Input schema

CSV/JSON columns (aliases auto-detected): `date`, `symbol`, `setup`
(strategy/pattern), `side`, `entry`, `exit`, `qty`, `pnl`
(profit/pl/net_pnl), `tags` (mistakes/labels; `;` `|` or `,` separated,
or a JSON list), `rules_followed` + `rules_total` (or a direct
`adherence` 0–1 or percent), `notes`. A `pnl` column is required, or
`entry`+`exit`+`qty` (+`side`) to derive it — derived P&L excludes
fees/slippage and is labeled as derived. `# SYNTHETIC` comments /
`"_synthetic": true` label sample data.

## Mistake taxonomy (published, auditable)

Canonical tags with accepted synonyms, e.g. `fomo/chased/late_entry →
fomo_chase`, `revenge/tilt → revenge_trade`, `too_big → oversized`,
`no_stoploss → no_stop`, `cut_winner → early_exit`, `off_plan →
ignored_plan` (full table: `python3 -m tradejournal taxonomy`).
Unknown tags are **kept as-is** and listed in
`unmapped_tags_kept_as_is`, never silently dropped or reclassified.

## Metrics (and their limits)

- Overall/by-group: trades, net P&L, win rate, avg win/loss,
  **expectancy per trade** (mean P&L), profit factor (gross win /
  gross loss; `null` when no losses), best/worst, small-sample flag.
- Equity curve = cumulative P&L in journal date order (starting equity
  is **not** assumed); max drawdown in $ on that curve.
- Adherence: mean adherence, fully-adherent share, and a descriptive
  fully-adherent vs rule-breaking stats split — correlation in this
  journal, not proof adherence caused the difference.
- Fees/slippage count only if the journal's P&L already includes them.
  Survivorship/journaling bias (unlogged trades) is invisible to the
  tool and surfaced only via coverage counts.

## LangChain tools

`tradejournal/langchain_tools.py`: `analyze_supplied_journal(path)`,
`journal_equity_and_expectancy(path)` — JSON strings, `@tool`-wrapped
when `langchain_core` is importable. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) requires coverage citation, small-sample labeling,
and calling synthetic data synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m tradejournal demo` on `examples/synthetic_journal.csv` —
**48 invented trades (seed 5), not Erik's journal**, across breakout /
pullback / mean_reversion setups with mistake tags and adherence
fields. The generated sample is a losing journal, which is the point of
the review. Rerun 2026-12-24:

- 48 trades, 2026-01-05..2026-04-23, 0 skipped; net P&L **−1,124.00**,
  win rate 33.3%, expectancy **−23.42/trade**, profit factor 0.679
- Max drawdown on cumulative P&L: **1,681.18**
- Adherence: mean 82.9%, fully adherent 56.3% of trades; fully-adherent
  expectancy **−4.01/trade** (27 trades) vs rule-breaking
  **−48.37/trade** (21 trades) — descriptive split of this sample
- By setup: pullback **+329.65** (16 trades, 56% win) vs breakout
  −741.35 and mean_reversion −712.30 (16 each, small samples)
- By mistake tag: oversized −624.80 (6), fomo_chase −340.01 (4),
  no_stop −156.28 (3), early_exit −129.45 (4); revenge_trade +234.72
  (4 trades — small-sample noise, labeled as such)

All sample-journal arithmetic; no advice, no prediction, no promise.

## Testing

11 tests, `python3 -m unittest discover -s tests`: import + overall
stats hand-checked, equity curve/drawdown, taxonomy normalization +
unmapped tags, adherence scoring split, adherence unavailable without
fields, derived P&L (long/short), by-setup/weekday/month grouping,
JSON import + errors, skipped-row counting, CLI demo/taxonomy/exit
codes, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the journal export. No broker
  connector is built or claimed; auto-import would be a separate,
  explicitly-approved step.
- **Paper/education only:** analysis only, no orders, no advice, no
  profit promises, no strategy generation.
- No R-multiple analysis without supplied risk-per-trade, no MAE/MFE
  without price paths, no statistical-significance claims — samples are
  labeled, not dressed up.

## License

MIT — see LICENSE.
