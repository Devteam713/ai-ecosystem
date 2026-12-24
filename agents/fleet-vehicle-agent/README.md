# Fleet/Vehicle Agent

Vehicle register, maintenance alerts by **date and mileage**, fuel log
with MPG and cost per mile, insurance/registration renewal alerts, repair
history and total cost of ownership — over a JSON file **you supply**.
Python 3.12, standard library only; no database, no connectors, no
network. Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies the fleet JSON**
(copy `examples/synthetic_fleet.json`'s shape, drop the `_label`).
Nothing here connects to an insurer, DMV, shop or telematics service or
claims to; the bundled example data is labeled synthetic everywhere it
appears. VINs, plates and policy numbers are **masked** (last 4 / last 2)
in every output, including the Markdown report.

## Quick start

```bash
cd ~/workspace/fleet-vehicle-agent
python3 -m fleetvehicle demo                                # labeled synthetic sample
python3 -m fleetvehicle summary     path/to/fleet.json      # everything, JSON
python3 -m fleetvehicle vehicles    path/to/fleet.json
python3 -m fleetvehicle maintenance path/to/fleet.json --alerts-only
python3 -m fleetvehicle fuel        path/to/fleet.json
python3 -m fleetvehicle renewals    path/to/fleet.json --window-days 45
python3 -m fleetvehicle repairs     path/to/fleet.json
python3 -m fleetvehicle costs       path/to/fleet.json
python3 -m fleetvehicle report      path/to/fleet.json      # Markdown
python3 -m fleetvehicle summary     path/to/fleet.json --vehicle truck-1 --as-of 2026-12-24
python3 -m unittest discover -s tests -v                    # 13 tests
```

JSON on stdout except `report` (Markdown by default; `--format json`,
`--out file`). Exit codes: **0** ok (unavailable values are reported
in-band, not errors), **2** usage/input error with a clean
`error: ...` on stderr.

## Input schema

```jsonc
{
  "_label": "SYNTHETIC ...",          // optional, echoed in outputs
  "as_of": "2026-12-24",              // optional; --as-of overrides
  "vehicles": [{"id", "name", "year", "make", "model", "vin", "plate",
                "current_mileage", "purchase_price", "purchase_date",
                "purchase_mileage",
                "insurance":    {"provider", "policy_number", "expires",
                                 "premium_annual"},
                "registration": {"expires", "fee"}}],
  "maintenance": [{"vehicle_id", "task", "last_done_date",
                   "last_done_mileage", "interval_days", "interval_miles",
                   "next_due_date", "next_due_mileage"}],
  "fuel_log": [{"vehicle_id", "date", "odometer", "gallons",
                "total_cost" /* or "price_per_gallon" */, "full_tank"}],
  "repairs":  [{"vehicle_id", "date", "description", "cost",
                "odometer", "shop"}],
  "expenses": [{"vehicle_id", "date", "category", "amount"}]
}
```

Every section except `vehicles` is optional. Rows referencing an unknown
`vehicle_id` are excluded from totals and reported as coverage warnings,
never silently dropped or assigned to another vehicle.

## Definitions (and their limits)

- **Maintenance status**: next due is the explicit
  `next_due_date`/`next_due_mileage` when supplied, else
  `last_done + interval`. **Overdue** when either dimension is past due,
  **due_soon** when either is inside the window (default 30 days /
  500 miles), **ok** otherwise, **unavailable** when neither dimension
  can be computed. Both `days_remaining` and `miles_remaining` are always
  reported so the triggering dimension is visible.
- **Renewals**: insurance/registration expiry vs the as-of date —
  overdue / due_soon (default 30-day window) / ok; no record or no expiry
  date → unavailable with the reason.
- **MPG**: full-tank to full-tank only. Between consecutive
  `full_tank: true` fills, miles = odometer difference, gallons = every
  fill after the first full up to and including the closing full;
  segments are listed and summed. Fewer than two full fills → unavailable,
  never estimated from partial fills.
- **Fuel cost per mile**: cost of fills after the earliest entry ÷
  odometer span (the first fill was bought before the span, so it is not
  charged to it). A fill's cost is `total_cost`, else
  `gallons × price_per_gallon`.
- **Total cost of ownership**: purchase price + fuel + repairs + other
  expenses, each component reported separately. Any missing component →
  TCO unavailable, with the **known subtotal** shown labeled as such; a
  partial sum is never presented as the total. `premium_annual` is a
  rate, not money paid, and is excluded — record actual insurance/
  registration payments under `expenses` to include them.
  TCO/mile needs both `current_mileage` and `purchase_mileage`.

## Architecture

```
fleet JSON ─▶ ingest.py       load/validate, masking, coverage, warnings
              ├─ register.py    vehicle register + renewal alerts
              ├─ maintenance.py date-and-mileage schedule/alerts
              ├─ fuel.py        MPG segments + fuel cost per mile
              ├─ costs.py       repair history + TCO
              └─ report.py      summary assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  3 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  fleet learning-loop feedback hook
```

Design invariant: **coverage before conclusions, missing = unavailable.**
Every output carries the as-of date, section counts, the data label and
warnings; a value whose inputs are absent returns
`{"value": null, "available": false, "reason": "..."}`.

## LangChain tools

`fleetvehicle/langchain_tools.py`: `fleet_summary(path, as_of="")`,
`maintenance_alerts(path, as_of="", window_days=30, window_miles=500)`,
`renewal_alerts_tool(path, as_of="", window_days=30)` — JSON strings,
wrapped with `@tool` when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing
coverage, quoting both maintenance dimensions, labeling synthetic data,
and keeping identifiers masked.

## Demo (real run on labeled synthetic data)

`python3 -m fleetvehicle demo` on `examples/synthetic_fleet.json` —
**invented vehicles, not Erik's or any real fleet's records** (fixed
as-of 2026-12-24). Rerun 2026-12-24:

- 2 vehicles, 5 maintenance tasks, 6 fuel entries, 3 repairs
- Maintenance: 1 overdue (truck tire rotation, −4 days), 1 due_soon
  (truck oil change, 300 miles remaining — mileage triggers, date is
  66 days out), 2 ok, 1 unavailable (no schedule supplied)
- Renewals: truck registration overdue (−23 days), truck insurance
  due_soon (17 days); car registration unavailable (no record)
- Truck MPG **30.0** (1,200 mi / 40 gal over 2 full-to-full segments),
  fuel cost/mile **0.10**, fuel total 165.00; car MPG unavailable (only
  one full fill), fuel cost/mile 0.08
- Truck repairs 2 totaling 1,070.00; TCO **30,520.00**
  (28,000 + 165 + 1,070 + 1,285), TCO/mile **1.2612** over 24,200 miles
- Car TCO unavailable (no purchase price); known subtotal 242.00

## Testing

13 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
identifier masking (full VIN/plate/policy absent from output), renewal
statuses, maintenance by date and by mileage incl. unavailable, MPG
full-to-full math + missing-cost unavailability, TCO complete vs
incomplete, repair totals, validation errors, unknown-vehicle warnings,
every CLI subcommand + exit codes, demo on the synthetic example,
LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the fleet JSON. No insurer/DMV/shop/
  telematics connectors are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- Tracking only: no bookings, payments, dispatch, route planning, driver
  management or safety certification of any vehicle.
- Mileage alerts are only as current as `current_mileage`; nothing reads
  an odometer. Dates are calendar days, one currency, no unit conversion
  (miles/gallons as supplied).
- Single-file, in-memory: right-sized for a household/small fleet log,
  not a fleet-management platform.

## License

MIT — see LICENSE.
