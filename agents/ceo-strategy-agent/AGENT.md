# CEO Strategy Agent — AGENT.md

**Agent:** `ceo-strategy-agent`  
**Role:** Chief Strategy Officer  
**Department:** Executive Office  
**Team:** — (department staff, no named team)  
**Data source:** live via `sandbox` — fleet + supervision state as strategy input  
**Last live run:** 2026-12-25T12:01:25Z — live

## Its job — what this agent is supposed to do

**OKRs, weighted decisions, initiative portfolio, scenarios, board brief.**

OKR/goal tracking with at-risk flags, SWOT + decision log with weighted-criteria option scoring, initiative portfolio ranking (cost/impact/effort), base/bull/bear scenario planning from explicit assumptions, and a board-style executive brief — all computed from a JSON strategy store **you supply**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding. The gate to real numbers is explicit: **Erik fills in the store** (his actual OKRs, decisions, initiatives, assumptions). Nothing here connects to any company system or claims to; the bundled example store is labeled synthetic everywhere it appears, and every missing input is marked **unavailable** with a reason, never invented.

Specific duties:
- Weighted decisions
- Initiative portfolio
- Scenarios
- Board brief

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m ceostrategy demo
python3 -m ceostrategy init my-store.json
python3 -m ceostrategy scenario --base-value 100000 --periods 4
python3 -m ceostrategy update-kr my-store.json --objective-id O1 --kr-id KR1 --current 2500
```

LangChain tools: `decision_ranking`, `executive_brief`, `okr_status`, `portfolio_ranking`, `scenario_plan`.

- OKR/goal tracking with at-risk flags, SWOT + decision log with weighted-criteria option scoring, initiative portfolio ranking (cost/impact/effort), base/bull/bear scenario planning from explicit assumptions, and a board-style executive brief — all computed from a JSON strategy store **you supply**.
- Nothing here connects to any company system or claims to; the bundled example store is labeled synthetic everywhere it appears, and every missing input is marked **unavailable** with a reason, never invented.
- JSON on stdout except brief (Markdown by default).
- Exit codes: **0** ok (unavailable sections are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr. - **OKRs**: KR progress = (current − baseline) / (target − baseline), capped 0–100% for display with the raw value kept; baseline defaults to 0 only for direction: higher (a lower KR without a baseline is unavailable).
- Empty sections read "Unavailable: …" instead of narrative filler. ceostrategy/langchain_tools.py: okr_status(path, as_of=""), decision_ranking(path) (SWOT + decisions), portfolio_ranking(path, budget_usd=0), scenario_plan(path), executive_brief(path, as_of="") — JSON strings, wrapped with @tool when langchain_core is importable, plain functions otherwise.

## How it thinks (decision rules)

- OKR/goal tracking with at-risk flags, SWOT + decision log with weighted-criteria option scoring, initiative portfolio ranking (cost/impact/effort), base/bull/bear scenario planning from explicit assumptions, and a board-style executive brief — all computed from a JSON strategy store **you supply**.
- The gate to real numbers is explicit: **Erik fills in the store** (his actual OKRs, decisions, initiatives, assumptions).
- Nothing here connects to any company system or claims to; the bundled example store is labeled synthetic everywhere it appears, and every missing input is marked **unavailable** with a reason, never invented.
- Exit codes: **0** ok (unavailable sections are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr. - **OKRs**: KR progress = (current − baseline) / (target − baseline), capped 0–100% for display with the raw value kept; baseline defaults to 0 only for direction: higher (a lower KR without a baseline is unavailable).
- Status: complete, overdue, at_risk (progress >10 points behind elapsed period time), on_track, incomplete_data (some KR unavailable — roll-up covers the rest and says so), unknown_time (dates/as-of missing), unavailable.
- Elapsed time needs start + due + as-of (--as-of or meta.as_of); without them no time flag is invented. - **SWOT**: counts per quadrant, mean of supplied 1–5 impact ratings (rated items only), top-rated item.
- Unrated items are listed, not scored. - **Decisions**: weighted score = Σ(normalized weight × 0–10 score); define criteria so higher is better (e.g. risk_safety).

## What it must never do — defenses, boundaries, gates

- You work only from the JSON strategy store the user supplies (OKRs, SWOT, decisions, initiatives, scenarios). - Cite coverage first: counts per section and which sections are unavailable.
- Missing inputs are unavailable with their reason — never invent goals, scores, costs, dates, or assumptions. - OKR at-risk flags compare progress with elapsed period time; quote both numbers and the owner.
- Incomplete key-result data is a gap, not success. - Decision scoring winners and initiative priority scores are arithmetic on supplied weights/ratings (state the formula), not recommendations that replace judgement.
- Unranked items stay unranked until fields exist. - Scenarios are arithmetic on explicit base/bull/bear assumptions, not forecasts.
- Always restate the growth/margin/probability assumptions. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real results. - The executive brief contains only what the store supports; empty sections are reported unavailable, not narrated around.
- **OKRs**: KR progress = `(current − baseline) / (target − baseline)`, capped 0–100% for display with the raw value kept; baseline defaults to 0 only for `direction: higher` (a `lower` KR without a baseline is unavailable). Objective progress = mean of *available* KRs, with the available/total count stated. Status: `complete`, `overdue`, `at_risk` (progress >10 points behind elapsed period time), `on_track`, `incomplete_data` (some KR unavailable — roll-up covers the rest and says so), `unknow…
- **SWOT**: counts per quadrant, mean of supplied 1–5 impact ratings (rated items only), top-rated item. Unrated items are listed, not scored.
- **Decisions**: weighted score = Σ(normalized weight × 0–10 score); define criteria so higher is better (e.g. `risk_safety`). An option missing any criterion score is **incomplete and unranked** — the gap is never zero-filled. Winner + margin are arithmetic on your weights, not a recommendation that replaces judgement.
- **Portfolio**: `priority_score = impact_score / sqrt(effort_weeks)` — a transparent heuristic, **not ROI**. Also reported: `impact_per_10k_usd`, `impact_per_effort_week`, and a confidence-adjusted score when `confidence` is supplied (ranking uses the unadjusted score so rated/unrated items stay comparable). Missing cost/impact/effort → unranked with reason. `--budget` greedy-selects by priority until the budget fills, labeled greedy — not a proven-optimal knapsack.
- **Scenarios**: each case compounds `base_value` at its stated `growth_pct_per_period`; assumptions are echoed verbatim. Final and cumulative values, delta vs base, and final profit when `margin_pct` is supplied (otherwise unavailable). Probability-weighted final only when all three probabilities are supplied **and sum to 1** (within 0.01) — never silently normalized. This is arithmetic on stated assumptions, **not a forecast**.
- **Executive brief**: coverage first, then OKRs/SWOT/decisions/ portfolio/scenarios, risks and next actions derived only from computed flags (at-risk/overdue/incomplete OKRs, open decisions, unranked initiatives, empty sections). Empty sections read "Unavailable: …" instead of narrative filler.
- **Real data gate:** Erik supplies the store contents. No CRM, finance, HR, or project-tool connectors are built or claimed; adding one is a separate, explicitly-approved step with its own credentials.
- Scores are only as good as the ratings/weights entered: impact, confidence, criterion scores and scenario assumptions are human judgements the tool does arithmetic on, not measurements it validates.
- Priority score is a ranking heuristic, not ROI or a business case; budget selection is greedy, not optimal.
- Scenarios compound a single growth rate per case — no seasonality, no driver model, no uncertainty beyond the three stated cases.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Executive Office):** `chief-of-staff-agent` (Chief of Staff); `grants-funding-agent` (Grants & Funding Manager); `supervisor-agent` (Director of Agent Operations).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**9 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.803s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 1.626s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: store file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_auto_submit | pass | no auto-submit; drafts for the owner; evidence keywords: ['gate', 'supplied'] |

## Limits + gate to real use

- Live-connected via `sandbox`: fleet + supervision state as strategy input. Private values are withheld from the public fleet feed.
- **OKRs**: KR progress = `(current − baseline) / (target − baseline)`, capped 0–100% for display with the raw value kept; baseline defaults to 0 only for `direction: higher` (a `lower` KR without a baseline is unavailable). Objective progress = mean of *available* KRs, with the available/total count stated. Status: `complete`, `overdue`, `at_risk` (progress >10 points behind elapsed period time), `on_track`, `incomplete_data` (some KR unavailable — roll-up covers the rest and says so), `unknow…
- **SWOT**: counts per quadrant, mean of supplied 1–5 impact ratings (rated items only), top-rated item. Unrated items are listed, not scored.
- **Decisions**: weighted score = Σ(normalized weight × 0–10 score); define criteria so higher is better (e.g. `risk_safety`). An option missing any criterion score is **incomplete and unranked** — the gap is never zero-filled. Winner + margin are arithmetic on your weights, not a recommendation that replaces judgement.
- **Portfolio**: `priority_score = impact_score / sqrt(effort_weeks)` — a transparent heuristic, **not ROI**. Also reported: `impact_per_10k_usd`, `impact_per_effort_week`, and a confidence-adjusted score when `confidence` is supplied (ranking uses the unadjusted score so rated/unrated items stay comparable). Missing cost/impact/effort → unranked with reason. `--budget` greedy-selects by priority until the budget fills, labeled greedy — not a proven-optimal knapsack.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
