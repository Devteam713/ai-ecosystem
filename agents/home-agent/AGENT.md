# Home Agent — AGENT.md

**Agent:** `home-agent`  
**Role:** Household Manager  
**Department:** Knowledge & Development  
**Team:** — (department staff, no named team)  
**Data source:** supplied — supplied household records  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Household inventory, maintenance, bills/subscriptions, warranties, chore rotation.**

Household inventory (item/room/value/warranty), maintenance schedule with due alerts, bills/subscriptions tracker with due alerts and a monthly total, warranty register with expiry alerts, and a chore rotation scheduler with a completion log — over a JSON file **you supply**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding. The gate to real numbers is explicit: **Erik supplies the home JSON** (copy `examples/synthetic_home.json`'s shape, drop the `_label`). Nothing here pays bills, controls smart-home devices or connects to a bank/utility, or claims to; the bundled example data is labeled synthetic everywhere it appears. Serial and account numbers are **masked** (last 4) in every output, including the Markdown report.

Specific duties:
- Household inventory
- Maintenance
- Bills/subscriptions
- Warranties
- Chore rotation

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m homeagent demo
python3 -m homeagent maintenance path/to/home.json --alerts-only
```

LangChain tools: `bill_alerts`, `chore_rotation`, `home_summary`.

- Household inventory (item/room/value/warranty), maintenance schedule with due alerts, bills/subscriptions tracker with due alerts and a monthly total, warranty register with expiry alerts, and a chore rotation scheduler with a completion log — over a JSON file **you supply**.
- The gate to real numbers is explicit: **Erik supplies the home JSON** (copy examples/synthetic_home.json's shape, drop the _label).
- Serial and account numbers are **masked** (last 4) in every output, including the Markdown report.
- JSON on stdout except report (Markdown by default; --format json, --out file). --as-of YYYY-MM-DD overrides the file's as_of (default today).
- Exit codes: **0** ok (unavailable values are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.

## How it thinks (decision rules)

- The gate to real numbers is explicit: **Erik supplies the home JSON** (copy examples/synthetic_home.json's shape, drop the _label).
- Exit codes: **0** ok (unavailable values are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- Any item without a value → grand total **unavailable**, with the **known subtotal** shown labeled as such; a partial sum is never presented as the total.
- Overdue / due_soon (default 30-day window) / ok / unavailable when neither can be computed. - **Bills**: next due is the explicit next_due when supplied (a past date is **overdue**), else the next occurrence of due_day on/after the as-of date, clamped to month end (due_day: 31 → Feb 28).
- Monthly total converts each frequency to a monthly equivalent (weekly ×52/12, quarterly ÷3, semiannual ÷6, annual ÷12); a bill missing amount or a known frequency makes the total unavailable with the known subtotal labeled.
- No people, or a chore with no interval, → that schedule is unavailable/skipped with the reason; assignments are never invented. - **Completion log**: done/logged rate overall, per person and per chore.
- A value whose inputs are missing is unavailable - say so with the reason, never estimate or invent it.

## What it must never do — defenses, boundaries, gates

- A value whose inputs are missing is unavailable - say so with the reason, never estimate or invent it.
- A known subtotal is not the total. - Bill due dates from due_day assume prior occurrences were paid; say so when quoting them.
- Monthly totals are monthly equivalents by frequency. - Serial and account numbers are masked in tool output; never ask for or repeat the full numbers. - Chore assignments follow the stated rotation; completion rates cover logged entries only. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as the user's real home. - Tracking only: no bill payment, no shopping, no smart-home control, no insurance valuation advice.
- **Inventory value**: total + value-by-room. Any item without a value → grand total **unavailable**, with the **known subtotal** shown labeled as such; a partial sum is never presented as the total. Values are as supplied — no depreciation or appraisal model.
- **Maintenance status**: next due is the explicit `next_due`, else `last_done + interval_days`. Overdue / due_soon (default 30-day window) / ok / unavailable when neither can be computed.
- **Bills**: next due is the explicit `next_due` when supplied (a past date is **overdue**), else the next occurrence of `due_day` on/after the as-of date, clamped to month end (`due_day: 31` → Feb 28). The due_day basis **assumes prior occurrences were paid** and says so in the output (`next_due_basis`). Monthly total converts each frequency to a monthly equivalent (weekly ×52/12, quarterly ÷3, semiannual ÷6, annual ÷12); a bill missing amount or a known frequency makes the total unavailable w…
- **Warranties**: expired / expiring_soon (default 30-day window) / active, from both the `warranties` list and inventory expiry dates.
- **Chore rotation**: chore *i*, occurrence *k* is assigned to `people[(i + k) % len(people)]` — consecutive occurrences rotate and different chores start on different people. Occurrences fall every `interval_days` from start + `start_offset_days` (default offset = chore index, staggering same-interval chores). No people, or a chore with no interval, → that schedule is unavailable/skipped with the reason; assignments are never invented.
- **Completion log**: done/logged rate overall, per person and per chore. The rate covers **logged entries only**; unlogged chores count neither way.
- **Real data gate:** Erik supplies the home JSON. No bank/utility/ smart-home connectors are built or claimed; adding one is a separate, explicitly-approved step with its own credentials.
- Tracking only: no bill payment, shopping, reminders/notifications, insurance valuation advice, or home automation.
- One currency, calendar-day granularity; bill amounts are as supplied (variable bills like electric are whatever figure you record — the monthly total is only as good as those inputs).
- Single-file, in-memory: right-sized for one household, not a property management platform.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Knowledge & Development):** `events-agent` (Events Manager); `health-agent` (Health Records Coordinator); `health-wellness-agent` (Wellness Coordinator); `learning-coach-agent` (Learning & Development Coach); `research-agent` (Research Director); `sustainability-esg-agent` (Sustainability / ESG Coordinator); `travel-agent` (Travel Coordinator).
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
| normal_demo | pass | exit=0 0.533s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=14 1.287s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read sandbox-missing-file.json: No such file or directory |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['masked', 'supplied', 'never'] |

## Limits + gate to real use

- **Supplied-data only:** supplied household records. Real use = Erik supplies the exports/records named in the README.
- **Inventory value**: total + value-by-room. Any item without a value → grand total **unavailable**, with the **known subtotal** shown labeled as such; a partial sum is never presented as the total. Values are as supplied — no depreciation or appraisal model.
- **Maintenance status**: next due is the explicit `next_due`, else `last_done + interval_days`. Overdue / due_soon (default 30-day window) / ok / unavailable when neither can be computed.
- **Bills**: next due is the explicit `next_due` when supplied (a past date is **overdue**), else the next occurrence of `due_day` on/after the as-of date, clamped to month end (`due_day: 31` → Feb 28). The due_day basis **assumes prior occurrences were paid** and says so in the output (`next_due_basis`). Monthly total converts each frequency to a monthly equivalent (weekly ×52/12, quarterly ÷3, semiannual ÷6, annual ÷12); a bill missing amount or a known frequency makes the total unavailable w…
- **Warranties**: expired / expiring_soon (default 30-day window) / active, from both the `warranties` list and inventory expiry dates.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
