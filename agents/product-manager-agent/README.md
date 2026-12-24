# Product Manager Agent

Roadmap + RICE prioritization, backlog/user stories, release-notes builder,
metrics tree (north star + inputs) and experiment log over a JSON store
**you own**. Python 3.12, standard library only; no database, no connectors,
no network. Original code, no vendor branding.

The gate to real product data is explicit: **Erik supplies/maintains the
JSON store** (by hand or via `add`). Nothing here connects to Jira, Linear,
GitHub, analytics or billing, or claims to; the bundled example is labeled
synthetic everywhere it appears. Missing values are **unavailable** with a
reason, never invented.

## Quick start

```bash
cd ~/workspace/product-manager-agent
python3 -m productmgr demo                                   # labeled synthetic sample
python3 -m productmgr add roadmap --title "CSV export" --quarter 2027-Q1 \
    --reach 500 --impact 1 --confidence 0.9 --effort 2       # creates product-store.json
python3 -m productmgr add story --persona analyst --need "to export filtered rows" \
    --benefit "I skip spreadsheet cleanup" --acceptance "CSV = filtered rows" \
    --points 3 --roadmap-id RM-1
python3 -m productmgr add experiment --name "Checklist" \
    --hypothesis "Checklist raises activation" --metric "activation %" \
    --baseline 20 --result 24 --decision ship
python3 -m productmgr add metric --name "weekly active teams" \
    --current 420 --target 600 --north-star
python3 -m productmgr list                                   # store as JSON
python3 -m productmgr score [--status planned] [--quarter 2027-Q1]
python3 -m productmgr release-notes --version v1.2 --date 2026-12-24
python3 -m productmgr report [--format json] [--out report.md]
python3 -m unittest discover -s tests -v                     # 14 tests
# All store commands accept --store path/to/store.json
```

JSON on stdout except `report`/`release-notes` (Markdown by default).
Exit codes: **0** ok (unavailable values are reported in-band), **2**
usage/input error with a clean `error: ...` on stderr.

## Architecture

```
product-store.json ─▶ core.py     store load/save + validation, RICE,
                                  stories, release notes, metrics, experiments
                      report.py   report assembly + Markdown rendering
cli.py                argparse: demo/add/list/score/release-notes/report
langchain_tools.py    4 tools over the same modules (plain functions if
                      langchain_core is absent) + SYSTEM_PROMPT
```

## Model and definitions (and their limits)

- **Roadmap items**: `id, title, quarter (YYYY-Qn), status`
  (planned/in_progress/shipped/deferred/cancelled), `type`
  (feature/fix/improvement/chore), optional owner/description, and RICE
  inputs. IDs auto-assign (`RM-1`, …) unless set in the JSON directly.
- **RICE** = `reach × impact × confidence / effort`. Conventions stated in
  validation errors: confidence is 0..1 (0.8 = 80%), effort is person-weeks,
  impact 3=massive/2=high/1=medium/0.5=low/0.25=minimal. An item missing any
  input is **unscored** with the missing fields named — reach is never
  guessed. RICE ranks; it does not decide (dependencies, strategy and
  deadlines are not modeled).
- **User stories**: persona/need/benefit rendered as "As a …, I want …, so
  that …", acceptance criteria list, points, status
  (backlog/ready/in_progress/done), optional roadmap link (validated).
  Unestimated stories count as 0 points and are counted separately, so point
  totals are a floor, not a forecast. No velocity/sprint forecasting.
- **Release notes**: shipped roadmap items + done stories only, grouped by
  type (New features / Fixes / Improvements / Chores). Nothing completed →
  says so instead of inventing notes.
- **Metrics tree**: one north star + input metrics, each current/target/unit.
  Progress = current/target × 100 and gap = target − current, only when both
  are recorded. Whether higher or lower is better is the owner's call (put
  it in the unit, e.g. "hours (lower is better)") — progress >100% on a
  lower-is-better metric means overshoot, and the tool says so rather than
  flipping the math silently.
- **Experiments**: hypothesis, metric, baseline, result, decision
  (ship/kill/iterate/pending). Lift = (result − baseline)/|baseline| × 100
  when both exist. No significance testing — sample sizes/variance are not
  in the store, so no p-values are claimed.

## LangChain tools

`productmgr/langchain_tools.py`: `product_report(store_path)`,
`rice_ranking(store_path)`, `make_release_notes(store_path, version="")`,
`metrics_and_experiments(store_path)` — JSON strings, wrapped with `@tool`
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires naming missing RICE
inputs, treating missing metric/experiment values as unavailable, and
calling synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m productmgr demo` runs on `examples/synthetic_product.json` —
**generated sample data, not Erik's or any real product's records** (see
`examples/README.md`). Rerun 2026-12-24:

- 6 roadmap items (3 shipped, 1 in progress, 2 planned) across 2026-Q4..2027-Q2
- RICE ranking: RM-3 Fix login redirect **2000**, RM-1 Onboarding checklist
  **800**, RM-5 Faster dashboard **320**, RM-2 CSV export **225**, RM-6
  Upgrade dependencies **45**; RM-4 Mobile push **unscored** (reach missing,
  deliberately)
- Backlog: 4 stories, points done 2 / in-progress 5 / ready 3, 1 unestimated
- North star weekly active teams 420/600 = **70.0%** (gap 180); activation
  35/50 = 70.0%; week-4 retention **unavailable** (current not recorded);
  support first response 6/4h = 150% (lower-is-better overshoot, labeled)
- Experiments: EXP-1 lift **+20.0%** (ship), EXP-2 **unavailable** (pending,
  no result), EXP-3 lift **−10.0%** (kill)
- Release notes: 4 completed items — 2 fixes, 1 improvement, 1 chore

## Testing

14 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
RICE math/ranking, missing-input unavailability, validation (quarter format,
confidence range, effort, statuses), story format + roadmap-link validation,
release-notes grouping/completed-only/empty-store honesty, metrics progress
+ missing north star, experiment lift/pending, CLI demo numbers,
add/list/score/report roundtrip, exit codes, Markdown report, LangChain
tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik maintains the store. No Jira/Linear/GitHub/
  analytics connectors are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- Single JSON file, last-writer-wins: right-sized for one product/team, not
  concurrent multi-editor use. Keep it in git if history matters.
- RICE inputs are estimates the owner supplies; the tool checks arithmetic
  and completeness, not whether reach/impact guesses are realistic.
- No sprint planning, velocity, dependency graph, or statistical
  significance — each needs data this store does not hold.

## License

MIT — see LICENSE.
