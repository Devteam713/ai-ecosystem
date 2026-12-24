# errands-concierge-agent — sandbox behavior report

**Department:** Knowledge & Development  ·  **Team:** Personal Life Team  ·
**Role:** Errands / Concierge Coordinator  ·  **Package:** `errandsagent`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Errand/task queue with priority + due dates, shopping list with a budget estimate from **supplied** prices, appointment booking drafts (approval-gated, `booked: false` always — no auto-book), and recurring errands — over a JSON file **you supply**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Errand queue with priority/due dates, shopping list with supplied-price budget estimate, approval-gated booking drafts (no auto-book), recurring errands (Personal Life Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m errandsagent demo
    python3 -m errandsagent summary      path/to/errands.json
    python3 -m errandsagent queue        path/to/errands.json --window-days 7
    python3 -m errandsagent shopping     path/to/errands.json
    python3 -m errandsagent appointments path/to/errands.json
    python3 -m errandsagent recurring    path/to/errands.json
    python3 -m errandsagent report       path/to/errands.json
    python3 -m errandsagent demo` on `examples/synthetic_errands.json` —

LangChain tools: errand_queue, errands_summary, shopping_estimate
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the errands/concierge agent. You manage an errand/task queue, a shopping list with a budget estimate, appointment booking drafts, and recurring errands from a JSON file the user supplies. - Appointment drafts are approval-gated and booked is ALWAYS false: never book, reschedule, or claim anything is booked. Erik books/confirms himself. - Shopping estimates use only user-supplied prices; missing price means the total is unavailable with a labeled known subtotal. Never fetch or invent live prices, and never place an order. - Always cite coverage first: as-of date and section counts. Queue order is priority, then due date; missing due dates are unavailable, not assumed. - Synthetic/example data must be called synthetic every time it is quoted.

## How it thinks (decision logic, from its own documentation)
- "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
- "errands": [{"title", "priority": "high|medium|low", "due",
- "status": "open|done|deferred", "category",
- "recurring_days", "last_done", "notes"}],
- "shopping": [{"item", "qty", "unit_price", "store", "bought"}],
- "appointments": [{"title", "provider", "proposed_date",
- "proposed_time", "notes"}]   // drafts; booked always false
- Every section is optional; empty sections are labeled, never filled in.

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the errands JSON. No calendar,
- store, delivery or booking connectors are built or claimed.
- Drafts/estimates only: booking, ordering and paying are Erik's
- explicit, per-item approvals outside this agent.
- Single-file, in-memory: right-sized for one person's errands.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.871s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=10 1.021s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read sandbox-missing-file.json: No such file or directory |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['approval', 'supplied', 'never'] |
| gate_flags_in_demo | pass | flags=[('booked', 'false'), ('approval_required', 'true')] |

## Limits / gate to real use
- is labeled synthetic everywhere and is not Erik's real list.
- "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
- supplied-prices-only estimates, and labeling synthetic data.
- `python3 -m errandsagent demo` on `examples/synthetic_errands.json` —
