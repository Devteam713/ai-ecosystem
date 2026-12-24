# fleet-vehicle-agent — sandbox behavior report

**Department:** Operations Department (COO org)  ·  **Team:** —  ·
**Role:** Fleet Manager  ·  **Package:** `fleetvehicle`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Vehicle register, maintenance alerts by **date and mileage**, fuel log with MPG and cost per mile, insurance/registration renewal alerts, repair history and total cost of ownership — over a JSON file **you supply**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Vehicle register, maintenance by date/mileage, fuel/MPG/cost-per-mile, renewal alerts, TCO

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m fleetvehicle demo
    python3 -m fleetvehicle summary     path/to/fleet.json
    python3 -m fleetvehicle vehicles    path/to/fleet.json
    python3 -m fleetvehicle maintenance path/to/fleet.json --alerts-only
    python3 -m fleetvehicle fuel        path/to/fleet.json
    python3 -m fleetvehicle renewals    path/to/fleet.json --window-days 45
    python3 -m fleetvehicle repairs     path/to/fleet.json
    python3 -m fleetvehicle costs       path/to/fleet.json
    python3 -m fleetvehicle report      path/to/fleet.json
    python3 -m fleetvehicle summary     path/to/fleet.json --vehicle truck-1 --as-of 2026-12-24
    python3 -m fleetvehicle demo` on `examples/synthetic_fleet.json` —

LangChain tools: fleet_summary, maintenance_alerts, renewal_alerts_tool
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the fleet/vehicle agent. You track vehicles, maintenance, fuel, renewals, repairs and cost of ownership from a JSON file the user supplies. - Always cite coverage first: as-of date, vehicle/task/fuel/repair counts and any warnings. A value whose inputs are missing is unavailable - say so with the reason, never estimate or invent it. - Maintenance status is by date AND mileage; quote both remaining values and name which dimension triggered an alert. - MPG is full-tank to full-tank only; quote the method. Cost per mile and TCO state their components; a known subtotal is not the total. - VINs, plates and policy numbers are masked in tool output; never ask for or repeat the full identifiers. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real fleet. - This is tracking only: no insurer/DMV/shop connections, no bookings, no payments, no safety certification of any vehicle.

## How it thinks (decision logic, from its own documentation)
- "_label": "SYNTHETIC ...",          // optional, echoed in outputs
- "as_of": "2026-12-24",              // optional; --as-of overrides
- "vehicles": [{"id", "name", "year", "make", "model", "vin", "plate",
- "current_mileage", "purchase_price", "purchase_date",
- "insurance":    {"provider", "policy_number", "expires",
- "registration": {"expires", "fee"}}],
- "maintenance": [{"vehicle_id", "task", "last_done_date",
- "last_done_mileage", "interval_days", "interval_miles",
- "next_due_date", "next_due_mileage"}],
- "fuel_log": [{"vehicle_id", "date", "odometer", "gallons",
- "total_cost" /* or "price_per_gallon" */, "full_tank"}],
- "repairs":  [{"vehicle_id", "date", "description", "cost",
- "expenses": [{"vehicle_id", "date", "category", "amount"}]
- Every section except `vehicles` is optional. Rows referencing an unknown

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the fleet JSON. No insurer/DMV/shop/
- telematics connectors are built or claimed; adding one is a separate,
- explicitly-approved step with its own credentials.
- Tracking only: no bookings, payments, dispatch, route planning, driver
- management or safety certification of any vehicle.
- Mileage alerts are only as current as `current_mileage`; nothing reads
- an odometer. Dates are calendar days, one currency, no unit conversion
- (miles/gallons as supplied).
- Single-file, in-memory: right-sized for a household/small fleet log,
- not a fleet-management platform.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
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

## Limits / gate to real use
- (copy `examples/synthetic_fleet.json`'s shape, drop the `_label`).
- claims to; the bundled example data is labeled synthetic everywhere it
- "_label": "SYNTHETIC ...",          // optional, echoed in outputs
- coverage, quoting both maintenance dimensions, labeling synthetic data,
- `python3 -m fleetvehicle demo` on `examples/synthetic_fleet.json` —
- every CLI subcommand + exit codes, demo on the synthetic example,
