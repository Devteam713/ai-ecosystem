# events-agent — sandbox behavior report

**Department:** Knowledge & Development  ·  **Team:** —  ·
**Role:** Events Manager  ·  **Package:** `events`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Event planning register over a JSON file **you supply**: event register, budget (planned vs actual with variance), RSVP/guest list (status counts, confirmed headcount, capacity flags), vendor/task timeline with due/overdue flags, and a run-of-show builder (ordered schedule exported as JSON or Markdown, with gap/overlap flags). Missing sections, capacity or actuals are reported **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Event planning, budget, RSVP/capacity, vendor/task timeline, run-of-show

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m events demo
    python3 -m events list      events.json
    python3 -m events summary   events.json --today 2026-03-01
    python3 -m events budget    events.json [--event "Name"]
    python3 -m events rsvp      events.json
    python3 -m events timeline  events.json --today 2026-03-01
    python3 -m events run-of-show events.json
    python3 -m events run-of-show events.json --format markdown
    python3 -m events add-event events.json --name "Party" --date 2026-05-01 --capacity 50
    python3 -m events add-guest events.json --name "A" --status confirmed --party-size 2
    python3 -m events set-rsvp  events.json --name "A" --status checked_in
    python3 -m events add-budget events.json --item Catering --planned 1500 --category food
    python3 -m events add-task  events.json --title "Book AV" --due 2026-04-01 --vendor "Example AV"
    python3 -m events add-schedule events.json --time 17:00 --title "Doors" --duration-min 30
    python3 -m events demo` on `examples/synthetic_events.json` — **one

LangChain tools: event_budget, event_rsvp, event_run_of_show, event_timeline, list_events
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the events agent. You maintain an event planning register the user supplies: budget (planned vs actual), RSVP/guest list with capacity flags, vendor/task timeline with overdue flags, and the run-of-show schedule. - Never invent events, guests, vendors, prices or dates. A missing section, capacity or actual amount is unavailable - say so with the reason. A partial actual total is never final spend; state coverage. - Overdue is computed against an explicit today date; state which date was used. - Synthetic/example data must be called synthetic every time its numbers are quoted. - Never send invitations, book vendors/venues, or spend money without Erik's explicit approval naming the exact action.

## How it thinks (decision logic, from its own documentation)
- or actuals are reported **unavailable**, never invented. Python 3.12,
- The gate to real event data is explicit: **Erik supplies the register
- ok (unavailable reported in-band), **2** usage/input error with a clean
- unavailable, not zero**, and `actual_total_recorded` is labeled
- `fill_pct`) need a `capacity` on the event, else unavailable. Unknown
- when `duration_min` is present (else unavailable). Consecutive items
- Decor has no actual yet (variance unavailable)
- Real data gate:** Erik supplies the register JSON. No

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the register JSON. No
- ticketing/RSVP/calendar/venue connectors are built or claimed; adding
- one is a separate, explicitly-approved step with its own credentials.
- Planning/tracking only: it sends no invitations, books no vendors or
- venues, and spends no money.
- Single JSON file, in-memory, no locking — don't run concurrent
- `add-*` writers. Guest contact details, if Erik puts them in the
- register, stay in that file; nothing is transmitted anywhere.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.493s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=16 0.922s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: [Errno 2] No such file or directory: 'sandbox-missing-file.json' |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['approval', 'supplied', 'never'] |

## Limits / gate to real use
- synthetic everywhere it appears.
- date used, and requires calling synthetic data synthetic.
- `python3 -m events demo` on `examples/synthetic_events.json` — **one
