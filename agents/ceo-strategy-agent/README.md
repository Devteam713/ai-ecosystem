# CEO Strategy Agent

OKR/goal tracking with at-risk flags, SWOT + decision log with
weighted-criteria option scoring, initiative portfolio ranking
(cost/impact/effort), base/bull/bear scenario planning from explicit
assumptions, and a board-style executive brief — all computed from a
JSON strategy store **you supply**. Python 3.12, standard library only;
no database, no connectors, no network. Original code, no vendor
branding.

The gate to real numbers is explicit: **Erik fills in the store** (his
actual OKRs, decisions, initiatives, assumptions). Nothing here connects
to any company system or claims to; the bundled example store is labeled
synthetic everywhere it appears, and every missing input is marked
**unavailable** with a reason, never invented.

## Quick start

```bash
cd ~/workspace/ceo-strategy-agent
python3 -m ceostrategy demo                                  # labeled synthetic sample
python3 -m ceostrategy init my-store.json                    # empty template
python3 -m ceostrategy okrs       my-store.json --as-of 2026-02-15
python3 -m ceostrategy swot       my-store.json
python3 -m ceostrategy decisions  my-store.json
python3 -m ceostrategy portfolio  my-store.json --budget 40000
python3 -m ceostrategy scenarios  my-store.json
python3 -m ceostrategy brief      my-store.json              # Markdown
python3 -m ceostrategy brief      my-store.json --format json --out brief.json
# Ad-hoc scenario — every assumption stated explicitly:
python3 -m ceostrategy scenario --base-value 100000 --periods 4 \
  --base-growth 5 --bull-growth 12 --bear-growth -2
# Grow the store from the CLI:
python3 -m ceostrategy add-okr my-store.json --json '{"id":"O1","title":"Grow revenue","owner":"Erik","start_date":"2026-01-01","due_date":"2026-03-31","key_results":[{"id":"KR1","title":"Revenue","baseline":0,"current":1000,"target":5000}]}'
python3 -m ceostrategy update-kr my-store.json --objective-id O1 --kr-id KR1 --current 2500
python3 -m ceostrategy add-swot my-store.json --quadrant strengths --text "..." --impact 4
python3 -m ceostrategy add-initiative my-store.json --json '{"id":"I1","title":"...","cost_usd":5000,"impact_score":7,"effort_weeks":3}'
python3 -m unittest discover -s tests -v                     # 15 tests
```

JSON on stdout except `brief` (Markdown by default). Exit codes: **0** ok
(unavailable sections are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Store schema

```jsonc
{
  "meta": {"synthetic": false, "label": null, "company": "...", "as_of": "2026-02-15"},
  "okrs": [{"id", "title", "owner", "period", "start_date", "due_date",
            "key_results": [{"id", "title", "unit", "baseline", "current",
                             "target", "direction": "higher|lower"}]}],
  "swot": {"strengths|weaknesses|opportunities|threats":
           [{"text", "impact": 1-5, "evidence"}]},
  "decisions": [{"id", "title", "date", "status": "open|decided",
                 "context", "chosen",
                 "criteria": [{"name", "weight"}],
                 "options": [{"name", "scores": {"<criterion>": 0-10}}]}],
  "initiatives": [{"id", "title", "status", "owner", "linked_okr",
                   "cost_usd", "impact_score": 0-10, "effort_weeks",
                   "confidence": 0-1}],
  "scenarios": [{"id", "name", "metric", "unit", "base_value", "periods",
                 "period_label",
                 "assumptions": {"base|bull|bear":
                   {"growth_pct_per_period", "margin_pct",
                    "probability", "drivers"}}}]
}
```

## How each piece computes (and its limits)

- **OKRs**: KR progress = `(current − baseline) / (target − baseline)`,
  capped 0–100% for display with the raw value kept; baseline defaults
  to 0 only for `direction: higher` (a `lower` KR without a baseline is
  unavailable). Objective progress = mean of *available* KRs, with the
  available/total count stated. Status: `complete`, `overdue`,
  `at_risk` (progress >10 points behind elapsed period time),
  `on_track`, `incomplete_data` (some KR unavailable — roll-up covers
  the rest and says so), `unknown_time` (dates/as-of missing),
  `unavailable`. Elapsed time needs start + due + as-of (`--as-of` or
  `meta.as_of`); without them no time flag is invented.
- **SWOT**: counts per quadrant, mean of supplied 1–5 impact ratings
  (rated items only), top-rated item. Unrated items are listed, not
  scored.
- **Decisions**: weighted score = Σ(normalized weight × 0–10 score);
  define criteria so higher is better (e.g. `risk_safety`). An option
  missing any criterion score is **incomplete and unranked** — the gap
  is never zero-filled. Winner + margin are arithmetic on your weights,
  not a recommendation that replaces judgement.
- **Portfolio**: `priority_score = impact_score / sqrt(effort_weeks)` —
  a transparent heuristic, **not ROI**. Also reported:
  `impact_per_10k_usd`, `impact_per_effort_week`, and a
  confidence-adjusted score when `confidence` is supplied (ranking uses
  the unadjusted score so rated/unrated items stay comparable). Missing
  cost/impact/effort → unranked with reason. `--budget` greedy-selects
  by priority until the budget fills, labeled greedy — not a
  proven-optimal knapsack.
- **Scenarios**: each case compounds `base_value` at its stated
  `growth_pct_per_period`; assumptions are echoed verbatim. Final and
  cumulative values, delta vs base, and final profit when `margin_pct`
  is supplied (otherwise unavailable). Probability-weighted final only
  when all three probabilities are supplied **and sum to 1** (within
  0.01) — never silently normalized. This is arithmetic on stated
  assumptions, **not a forecast**.
- **Executive brief**: coverage first, then OKRs/SWOT/decisions/
  portfolio/scenarios, risks and next actions derived only from
  computed flags (at-risk/overdue/incomplete OKRs, open decisions,
  unranked initiatives, empty sections). Empty sections read
  "Unavailable: …" instead of narrative filler.

## Architecture

```
JSON store ─▶ store.py      load/validate/save, coverage report
              ├─ okrs.py        KR progress, roll-up, at-risk flags
              ├─ decisions.py   SWOT summary, weighted option scoring
              ├─ portfolio.py   cost/impact/effort ranking, budget fit
              ├─ scenarios.py   base/bull/bear compounding
              └─ brief.py       brief assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  5 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

## LangChain tools

`ceostrategy/langchain_tools.py`: `okr_status(path, as_of="")`,
`decision_ranking(path)` (SWOT + decisions),
`portfolio_ranking(path, budget_usd=0)`, `scenario_plan(path)`,
`executive_brief(path, as_of="")` — JSON strings, wrapped with `@tool`
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage,
quoting unavailable reasons, stating scoring formulas and scenario
assumptions, and calling synthetic data synthetic every time.

## Demo (real run on labeled synthetic data)

`python3 -m ceostrategy demo` runs everything on
`examples/synthetic_strategy.json` — **hand-written sample data for a
fictional company, not Erik's or any real company's records** (see
`examples/README.md`). Rerun 2026-12-24:

- Coverage: 3 OKRs, 2 decisions, 5 initiatives, 1 scenario, 6 SWOT items
- OKRs as of 2026-02-15 (elapsed 50.56% of Q1): mean progress **37.83%**;
  O1 Grow revenue 51.0% on_track, O2 Reduce churn 37.5% **at_risk**,
  O3 Ship integrations 25.0% incomplete_data (1 of 2 KRs unavailable)
- Decision D1 (weights impact 3 / cost_efficiency 2 / risk_safety 1):
  Partner channel **7.8333** beats Expand direct sales 7.6667 (margin
  0.1666); Acquire a reseller unranked — missing risk_safety score
- Portfolio: #1 I1 Onboarding revamp priority 4.5, #2 I3 Pricing test
  4.2426 (impact/$10k 12.0, best), #3 I5 Support automation 4.0415,
  #4 I2 Enterprise pilot 2.8284; I4 unranked (no cost); known total
  cost $90,000; $40,000 budget greedy-selects I1+I3+I5 = $40,000,
  impact total 22
- Scenario S1 (revenue from 100,000, 4 quarters): base +5%/q final
  **121,550.62**, bull +12%/q **157,351.94**, bear −2%/q **92,236.82**;
  probability-weighted (0.5/0.2/0.3) **119,916.74** — sample arithmetic
  only
- Brief derives 3 risks/gaps and 4 next actions from those flags

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
KR progress math (higher/lower) + missing-input unavailability, at-risk/
incomplete/overdue flags, weighted scoring hand-checked + incomplete
option unranked, SWOT rated-only means, portfolio ranking/budget/
unranked/confidence, scenario compounding/margin/probability rules
(including refusing to normalize probabilities that don't sum to 1),
brief synthetic labeling + empty-store unavailability, every CLI
subcommand + exit codes, init/add/update round-trip with duplicate-id
refusal, demo, LangChain tools, store validation errors.

## Honest limits / gates

- **Real data gate:** Erik supplies the store contents. No CRM, finance,
  HR, or project-tool connectors are built or claimed; adding one is a
  separate, explicitly-approved step with its own credentials.
- Scores are only as good as the ratings/weights entered: impact,
  confidence, criterion scores and scenario assumptions are human
  judgements the tool does arithmetic on, not measurements it validates.
- Priority score is a ranking heuristic, not ROI or a business case;
  budget selection is greedy, not optimal.
- Scenarios compound a single growth rate per case — no seasonality,
  no driver model, no uncertainty beyond the three stated cases.
- Single JSON file, in-memory: right-sized for one company's strategy
  store, not a multi-user system; concurrent edits can overwrite.

## License

MIT — see LICENSE.
