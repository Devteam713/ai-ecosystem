# Cloud Cost Agent — AGENT.md

**Agent:** `cloud-cost-agent`  
**Role:** Cloud Cost Manager  
**Department:** Technology Department (CTO org)  
**Team:** Infrastructure Team  
**Data source:** gated via `vercel` — billing export not exposed by connector; supplied CSV only  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Supplied billing analysis, waste flags, budget alerts, unit cost (Infrastructure Team).**

Analysis of a **supplied billing CSV**: totals by service/account/tag, waste heuristics, budget alerts, month-over-month variance, unit cost. Python 3.12, standard library only; no cloud/billing APIs, no credentials. **Safety invariant: this agent executes NO infrastructure changes.** It never resizes, deletes, or purchases anything. Waste flags are labeled heuristics over supplied utilization figures, not provider findings. Missing budgets/units/utilization/months are **unavailable**, never invented. The bundled example is labeled synthetic everywhere it appears.

Specific duties:
- Supplied billing analysis
- Waste flags
- Budget alerts
- Unit cost (Infrastructure Team)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m cloudcost demo
python3 -m cloudcost waste billing.csv
python3 -m cloudcost variance billing.csv
```

LangChain tools: `analyze_billing`, `variance_report`, `waste_report`.

- Analysis of a **supplied billing CSV**: totals by service/account/tag, waste heuristics, budget alerts, month-over-month variance, unit cost.
- CSV columns: date,service,account,tag,cost[,resource,utilization_pct].
- Exit **0** ok (alerts/flags reported, not errors), **2** usage/input error (incl. secret-shaped input, refused un-echoed). - **Grouping**: total + by service/account/tag (empty tag = untagged). - **Waste heuristics (labeled)**: idle = utilization <5% while costing money; oversized candidate = <20%; untagged spend.
- No unit count = unavailable. cloudcost/langchain_tools.py: analyze_billing, waste_report, variance_report — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.
- SYSTEM_PROMPT (also SYSTEM_PROMPT.md) forbids infra changes and requires heuristic/synthetic labeling. python3 -m cloudcost demo on examples/synthetic_billing.csv — **generated sample data, not Erik's or any real account's records**: - 9 rows, total **1785.0** (Nov 750.0 → Dec 1035.0, **+285.0 / +38.0%**) - By service: compute 1300.0, database 315.0, storage 170.0; untagged 315.0 - Waste heuristics: idle 240.0, oversized candidate 200.0, untagged 315.0; 2 rows without utilization - Budgets (compute:500, total:1000): compute Dec **over** (780.0); total Nov ok at 75.0% - Unit cost at 2500 synthetic orders: **0.714/order** - **Real data gate:** Erik exports a billing CSV from his provider; no billing connector is built or claimed.

## How it thinks (decision rules)

- Missing budgets/units/utilization/months are **unavailable**, never invented.
- Exit **0** ok (alerts/flags reported, not errors), **2** usage/input error (incl. secret-shaped input, refused un-echoed). - **Grouping**: total + by service/account/tag (empty tag = untagged). - **Waste heuristics (labeled)**: idle = utilization <5% while costing money; oversized candidate = <20%; untagged spend.
- No budgets supplied = unavailable. - **Month-over-month**: total variance + latest-pair delta per service.
- Fewer than 2 months = unavailable. - **Unit cost**: total ÷ supplied units (orders/users/requests).
- No unit count = unavailable. cloudcost/langchain_tools.py: analyze_billing, waste_report, variance_report — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.
- Say so every time. - Missing budgets, units, utilization, or months are unavailable - never invent a number to fill the gap. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## What it must never do — defenses, boundaries, gates

- You analyze billing CSVs the user supplies. - No cloud/billing API calls, no credentials, no infra changes: you never resize, delete, or purchase anything. - Waste flags (idle/oversized/untagged) are labeled heuristics over supplied utilization figures, not provider findings.
- Say so every time. - Missing budgets, units, utilization, or months are unavailable - never invent a number to fill the gap. - Synthetic/example data must be called synthetic every time its numbers are quoted.
- **Grouping**: total + by service/account/tag (empty tag = `untagged`).
- **Waste heuristics (labeled)**: idle = utilization <5% while costing money; oversized candidate = <20%; untagged spend. Rows without utilization are counted separately, never assumed idle. Verify workload before changing anything — low average utilization can hide peaks.
- **Budget alerts**: per scope (`total` or a service) per month present; `warning` ≥80%, `over` >100%. No budgets supplied = unavailable.
- **Month-over-month**: total variance + latest-pair delta per service. Fewer than 2 months = unavailable.
- **Unit cost**: total ÷ supplied units (orders/users/requests). No unit count = unavailable.
- **Real data gate:** Erik exports a billing CSV from his provider; no billing connector is built or claimed. Currency is whatever the CSV uses.
- Utilization is only as good as the supplied figure; heuristics are starting points for human review, not savings guarantees.
- Single-file analysis; no forecasting, reservations, or discount modeling.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call — current gate: billing export not exposed by connector; supplied CSV only.
- **To teammates (Infrastructure Team):** `api-management-agent` (API Manager); `database-admin-agent` (Database Administrator); `release-engineering-agent` (Release Engineer).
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
| normal_demo | pass | exit=0 0.382s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 2.121s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: billing CSV not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied'] |
| gate_flags_in_demo | pass | flags=[('executed', 'false'), ('executed', 'false')] |

## Limits + gate to real use

- **Gated:** billing export not exposed by connector; supplied CSV only. Until that tap lands it runs on supplied data only, labeled as such — never faked as live.
- **Grouping**: total + by service/account/tag (empty tag = `untagged`).
- **Waste heuristics (labeled)**: idle = utilization <5% while costing money; oversized candidate = <20%; untagged spend. Rows without utilization are counted separately, never assumed idle. Verify workload before changing anything — low average utilization can hide peaks.
- **Budget alerts**: per scope (`total` or a service) per month present; `warning` ≥80%, `over` >100%. No budgets supplied = unavailable.
- **Month-over-month**: total variance + latest-pair delta per service. Fewer than 2 months = unavailable.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
