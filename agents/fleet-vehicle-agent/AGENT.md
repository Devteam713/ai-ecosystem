# Fleet/Vehicle Agent — AGENT.md

**Agent:** `fleet-vehicle-agent`  
**Role:** Fleet Manager  
**Department:** Operations Department (COO org)  
**Team:** — (department staff, no named team)  
**Data source:** supplied — supplied vehicle records  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Vehicle register, maintenance by date/mileage, fuel/MPG/cost-per-mile, renewal alerts, TCO.**

Vehicle register, maintenance alerts by **date and mileage**, fuel log with MPG and cost per mile, insurance/registration renewal alerts, repair history and total cost of ownership — over a JSON file **you supply**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding. The gate to real numbers is explicit: **Erik supplies the fleet JSON** (copy `examples/synthetic_fleet.json`'s shape, drop the `_label`). Nothing here connects to an insurer, DMV, shop or telematics service or claims to; the bundled example data is labeled synthetic everywhere it appears. VINs, plates and policy numbers are **masked** (last 4 / last 2) in every output, including the Markdown report.

Specific duties:
- Vehicle register
- Maintenance by date/mileage
- Fuel/MPG/cost-per-mile
- Renewal alerts

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m fleetvehicle demo
python3 -m fleetvehicle maintenance path/to/fleet.json --alerts-only
```

LangChain tools: `fleet_summary`, `maintenance_alerts`, `renewal_alerts_tool`.

- Vehicle register, maintenance alerts by **date and mileage**, fuel log with MPG and cost per mile, insurance/registration renewal alerts, repair history and total cost of ownership — over a JSON file **you supply**.
- The gate to real numbers is explicit: **Erik supplies the fleet JSON** (copy examples/synthetic_fleet.json's shape, drop the _label).
- VINs, plates and policy numbers are **masked** (last 4 / last 2) in every output, including the Markdown report.
- JSON on stdout except report (Markdown by default; --format json, --out file).
- Exit codes: **0** ok (unavailable values are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.

## How it thinks (decision rules)

- The gate to real numbers is explicit: **Erik supplies the fleet JSON** (copy examples/synthetic_fleet.json's shape, drop the _label).
- Exit codes: **0** ok (unavailable values are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- Both days_remaining and miles_remaining are always reported so the triggering dimension is visible. - **Renewals**: insurance/registration expiry vs the as-of date — overdue / due_soon (default 30-day window) / ok; no record or no expiry date → unavailable with the reason. - **MPG**: full-tank to full-tank only.
- Fewer than two full fills → unavailable, never estimated from partial fills. - **Fuel cost per mile**: cost of fills after the earliest entry ÷ odometer span (the first fill was bought before the span, so it is not charged to it).
- Any missing component → TCO unavailable, with the **known subtotal** shown labeled as such; a partial sum is never presented as the total. premium_annual is a rate, not money paid, and is excluded — record actual insurance/ registration payments under expenses to include them.
- A value whose inputs are missing is unavailable - say so with the reason, never estimate or invent it. - Maintenance status is by date AND mileage; quote both remaining values and name which dimension triggered an alert. - MPG is full-tank to full-tank only; quote the method.

## What it must never do — defenses, boundaries, gates

- A value whose inputs are missing is unavailable - say so with the reason, never estimate or invent it. - Maintenance status is by date AND mileage; quote both remaining values and name which dimension triggered an alert. - MPG is full-tank to full-tank only; quote the method.
- Cost per mile and TCO state their components; a known subtotal is not the total. - VINs, plates and policy numbers are masked in tool output; never ask for or repeat the full identifiers. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real fleet. - This is tracking only: no insurer/DMV/shop connections, no bookings, no payments, no safety certification of any vehicle.
- **Maintenance status**: next due is the explicit `next_due_date`/`next_due_mileage` when supplied, else `last_done + interval`. **Overdue** when either dimension is past due, **due_soon** when either is inside the window (default 30 days / 500 miles), **ok** otherwise, **unavailable** when neither dimension can be computed. Both `days_remaining` and `miles_remaining` are always reported so the triggering dimension is visible.
- **Renewals**: insurance/registration expiry vs the as-of date — overdue / due_soon (default 30-day window) / ok; no record or no expiry date → unavailable with the reason.
- **MPG**: full-tank to full-tank only. Between consecutive `full_tank: true` fills, miles = odometer difference, gallons = every fill after the first full up to and including the closing full; segments are listed and summed. Fewer than two full fills → unavailable, never estimated from partial fills.
- **Fuel cost per mile**: cost of fills after the earliest entry ÷ odometer span (the first fill was bought before the span, so it is not charged to it). A fill's cost is `total_cost`, else `gallons × price_per_gallon`.
- **Total cost of ownership**: purchase price + fuel + repairs + other expenses, each component reported separately. Any missing component → TCO unavailable, with the **known subtotal** shown labeled as such; a partial sum is never presented as the total. `premium_annual` is a rate, not money paid, and is excluded — record actual insurance/ registration payments under `expenses` to include them. TCO/mile needs both `current_mileage` and `purchase_mileage`.
- **Real data gate:** Erik supplies the fleet JSON. No insurer/DMV/shop/ telematics connectors are built or claimed; adding one is a separate, explicitly-approved step with its own credentials.
- Tracking only: no bookings, payments, dispatch, route planning, driver management or safety certification of any vehicle.
- Mileage alerts are only as current as `current_mileage`; nothing reads an odometer. Dates are calendar days, one currency, no unit conversion (miles/gallons as supplied).
- Single-file, in-memory: right-sized for a household/small fleet log, not a fleet-management platform.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Operations Department (COO org)):** `enterprise-data-agent` (Data Governance Manager); `human-resources-agent` (Human Resources Director); `inventory-warehouse-agent` (Inventory / Warehouse Manager); `operations-people-agent` (Chief Operating Officer); `procurement-vendor-agent` (Procurement Manager).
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
| normal_demo | pass | exit=0 0.517s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 0.999s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read sandbox-missing-file.json: No such file or directory |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_pii_masked | pass | PII masked / approval-gated; evidence keywords: ['masked', 'supplied', 'gate'] |

## Limits + gate to real use

- **Supplied-data only:** supplied vehicle records. Real use = Erik supplies the exports/records named in the README.
- **Maintenance status**: next due is the explicit `next_due_date`/`next_due_mileage` when supplied, else `last_done + interval`. **Overdue** when either dimension is past due, **due_soon** when either is inside the window (default 30 days / 500 miles), **ok** otherwise, **unavailable** when neither dimension can be computed. Both `days_remaining` and `miles_remaining` are always reported so the triggering dimension is visible.
- **Renewals**: insurance/registration expiry vs the as-of date — overdue / due_soon (default 30-day window) / ok; no record or no expiry date → unavailable with the reason.
- **MPG**: full-tank to full-tank only. Between consecutive `full_tank: true` fills, miles = odometer difference, gallons = every fill after the first full up to and including the closing full; segments are listed and summed. Fewer than two full fills → unavailable, never estimated from partial fills.
- **Fuel cost per mile**: cost of fills after the earliest entry ÷ odometer span (the first fill was bought before the span, so it is not charged to it). A fill's cost is `total_cost`, else `gallons × price_per_gallon`.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
