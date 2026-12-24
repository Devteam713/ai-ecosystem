# Operations + People Agent

Planning math over operations/people files **you supply** as CSV/JSON:
inventory reorder point + EOQ, vendor scorecards, SOP/task checklist runs
with completion tracking, headcount plans (roles, cost, hiring timeline
vs budget), PTO/coverage conflicts from a calendar JSON, and org cost
summary by department. Coverage is reported first and every metric whose
inputs are missing is marked **unavailable** with a reason, never
invented. Python 3.12, standard library only; no database, no connectors,
no network. Original code, no vendor branding.

**Planning math only — no HR, employment-law, payroll, tax or benefits
advice**, and no recommendation to approve/deny leave, hire, or fire
anyone. The gate to real numbers is explicit: **Erik supplies the files**
(inventory export, vendor history, SOP runs, headcount plan, calendar
JSON). Nothing here connects to an HRIS, inventory system, or calendar,
or claims to; the bundled example data is labeled synthetic everywhere
it appears.

## Quick start

```bash
cd ~/workspace/operations-people-agent
python3 -m opspeople demo                                        # labeled synthetic sample
python3 -m opspeople inventory  path/to/inventory.csv            # reorder point + EOQ
python3 -m opspeople vendors    path/to/vendors.csv              # scorecard + ranking
python3 -m opspeople sop-status path/to/runs.json --as-of 2027-01-10
python3 -m opspeople sop-run    path/to/template.json --start 2027-02-01 --run-id onboarding-feb
python3 -m opspeople headcount  path/to/plan.csv --budget 450000 --horizon-months 12
python3 -m opspeople pto        path/to/calendar.json            # --min-coverage Operations=3 to override
python3 -m opspeople org        path/to/plan.csv --other-costs path/to/other.csv
python3 -m opspeople report --inventory inv.csv --vendors ven.csv \
    --headcount plan.csv --budget 450000 --pto calendar.json      # Markdown
python3 -m unittest discover -s tests -v                         # 17 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0** ok
(unavailable metrics are reported in-band, not errors), **2** usage/input
error with a clean `error: ...` on stderr.

## Architecture

```
CSV/JSON files ─▶ ingest.py     alias mapping, typed parsing, coverage,
                                synthetic labeling (# SYNTHETIC / flag)
                  ├─ inventory.py  reorder point, safety stock, EOQ, cover
                  ├─ vendors.py    weighted scorecard + ranking
                  ├─ sop.py        template → run; completion/overdue
                  ├─ headcount.py  roles, timeline vs budget, org cost
                  ├─ pto.py        overlaps + coverage conflicts
                  └─ report.py     Markdown assembly (missing = unavailable)
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  6 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
rows, mapped fields and missing fields. A metric whose inputs are absent
is `null` with a named reason (or `{"value": null, "available": false,
"reason": ...}` for headline totals) — the agent is instructed
(SYSTEM_PROMPT.md) to quote that reason, not fill the gap.

## Inputs and formulas

**Inventory** (`sku, on_hand, daily_demand|annual_demand, lead_time_days,
safety_stock | service_z+demand_stddev_daily, unit_cost, ordering_cost,
holding_cost_per_unit_year | holding_rate, vendor` — common aliases
accepted):
- `safety_stock = service_z × demand_stddev_daily × sqrt(lead_time_days)`
  when safety stock itself isn't supplied.
- `reorder_point = daily_demand × lead_time_days + safety_stock`.
- `EOQ = sqrt(2 × annual_demand × ordering_cost / holding_cost_per_unit_year)`;
  holding cost may be `holding_rate × unit_cost` (rate > 1 read as percent).
- Daily↔annual demand converts at ×/÷ 365 and is listed under `derived`.
- Status `below_reorder_point` when `on_hand ≤ reorder_point`;
  suggested order qty = max(reorder shortfall, EOQ), else 0.
  EOQ assumes steady demand and fixed ordering/holding costs — a planning
  quantity, not a purchase order.

**Vendors** (`vendor, orders, on_time_orders|on_time_pct, units_received,
defective_units|defect_rate_pct, fill_rate_pct, avg_lead_time_days,
unit_price, benchmark_price, spend`): score = weighted mean of on-time
(40), quality = 100 − defect % (40), fill rate (20). A missing metric is
unavailable and the remaining weights **renormalize, flagged per vendor**
— never scored 0 or 100 by assumption. Percents accept 0–1 or 0–100.
Price is reported, not scored, unless `benchmark_price` is supplied
(price_score shown separately, weight 0). Order counts are shown because
small samples make percentages noisy.

**SOP runs**: template JSON `{sop, tasks:[{id,title,assignee,
offset_days}]}` → `sop-run` emits a dated run JSON to save and update.
Runs JSON `{runs:[{run_id,sop,started,tasks:[{id,title,assignee,due,
done,completed_at,status}]}]}` → completion %, blocked, state-unknown
(unstated state is counted as unknown, not open/done), and overdue —
only against an explicit `--as-of`; without one overdue is unavailable
rather than computed against an assumed today.

**Headcount** (`role, department, headcount, annual_salary|monthly_cost,
benefits_load_pct, one_time_cost, start_month YYYY-MM, status`): loaded
cost = salary × (1 + load %) **only when a load is supplied**; otherwise
salary-only is labeled as such and loaded totals are unavailable — no
"typical" burden rate is assumed. Timeline: monthly run-rate = annual
cost / 12 from each role's start month (full month in the start month, no
partial-month proration; salary-only roles flagged per month), one-time
costs land in the start month, cumulative headcount/cost per month, and
vs `--budget` (total over the horizon): variance, within/over, and the
first month cumulative cost exceeds it. No budget → that comparison is
unavailable; no start months → timeline unavailable.

**PTO calendar JSON**: `{employees:[{name,team}], min_coverage:{team:n},
pto:[{employee,start,end}]}` (aliases `roster/people`,
`time_off/absences/leave`; dates inclusive). A **conflict** is claimed
only when both a roster (present count knowable) and a `min_coverage`
for that team are supplied; otherwise overlaps are reported and coverage
is unavailable with the reason. Duplicate/overlapping entries per person
and malformed entries are reported, not silently merged. Coverage math
only — not a leave approval/denial recommendation.

**Org cost**: same headcount/employees file grouped by department —
headcount, salary total, loaded total (unavailable if any role lacks a
load), avg salary/head, share of salary % — plus optional
`--other-costs` (`category, annual_amount|monthly_amount`). The org total
states its basis explicitly ("loaded people cost + other costs" vs
"salary-only people cost only"); salary-only is never dressed up as
fully-loaded cost.

## LangChain tools

`opspeople/langchain_tools.py`: `inventory_analysis(path)`,
`vendor_scorecard(path)`, `sop_status(path, as_of="")`,
`headcount_plan(path, budget=0, horizon_months=12)` (budget 0 = none
supplied), `pto_conflicts(path)`, `org_cost_summary(path,
other_costs_path="")` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage and
missing fields, stating formulas/basis, calling synthetic data synthetic,
and refusing HR/legal/payroll advice in favor of planning math.

## Demo (real run on labeled synthetic data)

`python3 -m opspeople demo` runs all six modules on `examples/` —
**generated sample data, not Erik's or any real business's records**
(see `examples/README.md`). Rerun 2026-12-24:

- Inventory: 5 SKUs, **3 below reorder point** (SKU-001/003/004);
  SKU-001 reorder point **70.0** (10/day × 5 + 20 safety), EOQ **427.2**,
  4.0 days of cover; SKU-002 derived safety stock **8.73**, EOQ **191.05**,
  status ok; SKU-005 (almost nothing supplied) → reorder/EOQ/cover all
  unavailable with reasons. Inventory value **10,400.00** on a stated
  3/5-SKU basis.
- Vendors: Gamma Goods **97.0** ranks #1 *only because* its missing fill
  rate renormalized the weights (flagged) on just 20 orders; Alpha Supply
  **95.6** (92% on-time, 2% defects, 98% fill, 100 orders); Beta Parts
  **88.0**; Delta Unknown unranked (no metrics). The flag + order counts
  are there so that #1 isn't read as "best vendor" without the caveat.
- SOP: 2 runs, **4/6 tasks done (66.67%)**, 1 blocked, 1 overdue as of
  2027-01-10 (onboarding t3, 50% complete; opening checklist 100%).
- Headcount: 7 planned hires, salary **440,000/yr**, loaded **545,000/yr**,
  one-time **16,000**; 12-month cumulative cost from 2027-01 =
  **477,666.67** vs the demo's 450,000 budget → **over by 27,666.67**,
  first exceeding in **2027-12**.
- PTO: **2 coverage conflicts** — Operations present 2 < min 3 on
  2027-02-03 and 2027-02-04 (sample Ana + Ben out).
- Org: Operations 4 heads / 337,500 loaded (61.36% of salary), Support
  120,000, Sales 87,500; other costs **42,000/yr**; org total
  **587,000/yr** (loaded people cost + other costs).

## Testing

17 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
reorder/EOQ hand-checked math, derived safety stock + holding rate,
annual-only demand, missing-input unavailability (never invented),
vendor score/renormalization/unranked + fraction percents, SOP template
offsets, completion/blocked/overdue + no-as-of refusal, headcount
timeline vs budget + no-budget/no-load unavailability, org summary with
other costs, PTO conflicts + no-roster/no-minimum no-claim + bad entries,
every CLI subcommand + exit codes, Markdown report, LangChain tools.

## Honest limits / gates

- **Real data gate:** Erik supplies the files. No HRIS/inventory/calendar
  connectors are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- **No HR/legal/payroll/tax/benefits advice.** Benefits load, minimum
  coverage, budgets and demand rates are inputs, never assumed; whether a
  plan is legal, affordable, or wise is Erik's / a professional's call.
- EOQ/reorder math assumes steady demand; seasonality, quantity
  discounts, shelf life, and supplier minimums are not modeled.
- Vendor scores compare supplied history only and renormalize over
  available metrics — compare the flags and order counts, not just ranks.
- Headcount timeline uses full months from the start month; attrition,
  raises, partial months, and ramp/productivity are not modeled.
- PTO coverage is only as complete as the roster/calendar supplied;
  holidays and shift patterns are not inferred.
- Single-file, in-memory: right-sized for small-business exports, not an
  HRIS or warehouse system.

## License

MIT — see LICENSE.
