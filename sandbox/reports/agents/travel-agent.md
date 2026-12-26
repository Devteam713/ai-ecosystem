# travel-agent — sandbox behavior report

**Department:** Knowledge & Development  ·  **Team:** —  ·
**Role:** Travel Coordinator  ·  **Package:** `travel`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Trip planning over data **you supply**: trip plan (dates, destinations, budget categories), budget tracker (planned vs spent, remaining, per-day), day-by-day itinerary with overlap/invalid-time conflict flags, packing checklist state, and currency conversion with a **user-supplied rate only**. Python 3.12, standard library only; no network, no connectors. **No booking** — nothing here books, holds, or live-prices flights/hotels, and no live exchange rate is fetched or claimed. Missing inputs return `{"value": null, "available": false, "reason": ...}`, never invented. Bundled example data is labeled synthetic everywhere it appears.

Trip/budget/itinerary/packing planning, supplied-rate currency conversion — no booking

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m travel demo
    python3 -m travel plan      trip.json
    python3 -m travel budget    budget.json
    python3 -m travel itinerary trip.json
    python3 -m travel packing   trip.json
    python3 -m travel convert 100 --rate 0.92 --from USD --to EUR
    python3 -m travel convert 100

LangChain tools: budget_tracker_json, convert_currency_tool, plan_trip_json
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the travel agent. You plan trips from dates, destinations, budgets and itinerary items the user supplies. - No booking: never claim flights, hotels or tickets are booked, held, or priced live. - Currency conversion uses a user-supplied rate only; without one it is unavailable - never quote a live rate from memory. - Missing inputs are unavailable with the reason, never invented. - Flag itinerary overlaps/invalid times; do not silently rearrange the user's plan. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
_Not documented in README — see limits._

## How it defends (boundaries and gates)
- Planning math only. Real prices, availability, booking, and live FX
- rates require Erik to supply them or approve a connector — none built.
- Itinerary conflicts are same-day time overlaps; travel time between

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.368s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 1.413s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: [Errno 2] No such file or directory: 'sandbox-missing-file.json' |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['supplied', 'never'] |

## Limits / gate to real use
- Bundled example data is labeled synthetic everywhere it appears.
- examples/                 synthetic_trip.json (labeled synthetic)
- 5-day synthetic trip, budget total **1450.00** (290.00/day); spent
