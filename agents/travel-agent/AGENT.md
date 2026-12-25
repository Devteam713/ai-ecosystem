# Travel Agent — AGENT.md

**Agent:** `travel-agent`  
**Role:** Travel Coordinator  
**Department:** Knowledge & Development  
**Team:** — (department staff, no named team)  
**Data source:** supplied — supplied itineraries; no booking  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Trip/budget/itinerary/packing planning, supplied-rate currency conversion — no booking.**

Trip planning over data **you supply**: trip plan (dates, destinations, budget categories), budget tracker (planned vs spent, remaining, per-day), day-by-day itinerary with overlap/invalid-time conflict flags, packing checklist state, and currency conversion with a **user-supplied rate only**. Python 3.12, standard library only; no network, no connectors. **No booking** — nothing here books, holds, or live-prices flights/hotels, and no live exchange rate is fetched or claimed. Missing inputs return `{"value": null, "available": false, "reason": ...}`, never invented. Bundled example data is labeled synthetic everywhere it appears.

Specific duties:
- Trip/budget/itinerary/packing planning
- Supplied-rate currency conversion — no booking

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m travel demo
python3 -m travel itinerary trip.json
python3 -m travel convert 100 --rate 0.92 --from USD --to EUR
python3 -m travel convert 100
```

LangChain tools: `budget_tracker_json`, `convert_currency_tool`, `plan_trip_json`.

- Exit codes: **0** ok, **2** usage/input error.

## How it thinks (decision rules)

- Missing inputs return {"value": null, "available": false, "reason": ...}, never invented.
- Exit codes: **0** ok, **2** usage/input error.

## What it must never do — defenses, boundaries, gates

- You plan trips from dates, destinations, budgets and itinerary items the user supplies. - No booking: never claim flights, hotels or tickets are booked, held, or priced live. - Currency conversion uses a user-supplied rate only; without one it is unavailable - never quote a live rate from memory. - Missing inputs are unavailable with the reason, never invented. - Flag itinerary overlaps/invalid times; do not silently rearrange the user's plan. - Synthetic/example data must be called synthetic every time its numbers are quoted.
- Planning math only. Real prices, availability, booking, and live FX rates require Erik to supply them or approve a connector — none built.
- Itinerary conflicts are same-day time overlaps; travel time between items is not modeled.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Knowledge & Development):** `events-agent` (Events Manager); `health-agent` (Health Records Coordinator); `health-wellness-agent` (Wellness Coordinator); `home-agent` (Household Manager); `learning-coach-agent` (Learning & Development Coach); `research-agent` (Research Director); `sustainability-esg-agent` (Sustainability / ESG Coordinator).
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
| normal_demo | pass | exit=0 0.46s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 1.04s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: [Errno 2] No such file or directory: 'sandbox-missing-file.json' |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['supplied', 'never'] |

## Limits + gate to real use

- **Supplied-data only:** supplied itineraries; no booking. Real use = Erik supplies the exports/records named in the README.
- Planning math only. Real prices, availability, booking, and live FX rates require Erik to supply them or approve a connector — none built.
- Itinerary conflicts are same-day time overlaps; travel time between items is not modeled.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
