# Events Agent

Event planning register over a JSON file **you supply**: event register,
budget (planned vs actual with variance), RSVP/guest list (status counts,
confirmed headcount, capacity flags), vendor/task timeline with
due/overdue flags, and a run-of-show builder (ordered schedule exported
as JSON or Markdown, with gap/overlap flags). Missing sections, capacity
or actuals are reported **unavailable**, never invented. Python 3.12,
standard library only; no database, no connectors, no network. Original
code, no vendor branding.

The gate to real event data is explicit: **Erik supplies the register
JSON**. Nothing here connects to a ticketing/RSVP service, calendar or
venue, sends invitations, or claims to; bundled example data is labeled
synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/events-agent
python3 -m events demo                                       # labeled synthetic sample
python3 -m events list      events.json
python3 -m events summary   events.json --today 2026-03-01   # budget+rsvp+timeline+run-of-show
python3 -m events budget    events.json [--event "Name"]
python3 -m events rsvp      events.json
python3 -m events timeline  events.json --today 2026-03-01   # overdue vs explicit date
python3 -m events run-of-show events.json                    # JSON
python3 -m events run-of-show events.json --format markdown
python3 -m events add-event events.json --name "Party" --date 2026-05-01 --capacity 50
python3 -m events add-guest events.json --name "A" --status confirmed --party-size 2
python3 -m events set-rsvp  events.json --name "A" --status checked_in
python3 -m events add-budget events.json --item Catering --planned 1500 --category food
python3 -m events add-task  events.json --title "Book AV" --due 2026-04-01 --vendor "Example AV"
python3 -m events add-schedule events.json --time 17:00 --title "Doors" --duration-min 30
python3 -m unittest discover -s tests -v                     # 16 tests
```

JSON on stdout except `run-of-show --format markdown`. Exit codes: **0**
ok (unavailable reported in-band), **2** usage/input error with a clean
`error: ...` on stderr. With multiple events in a register, per-event
commands require `--event "Name"`; ambiguity is an error naming the
events, never a guess. `add-*`/`set-rsvp` rewrite the register in place.

## Register format

```json
{"events": [{"name","date","venue"?,"capacity"?,
  "budget":   [{"item","category"?,"planned","actual"?,"vendor"?}],
  "guests":   [{"name","status","party_size"?,"contact"?}],
  "tasks":    [{"title","owner"?,"vendor"?,"due","status"}],
  "schedule": [{"time","title","duration_min"?,"owner"?,"notes"?}]}]}
```

Guest statuses: `invited confirmed declined maybe waitlist checked_in`.
Task statuses: `todo in_progress done blocked cancelled`. Dates are ISO
`YYYY-MM-DD`, schedule times `HH:MM` 24h on the event day.

## Definitions and limits

- **Budget**: variance = actual − planned (+ = over budget), per item and
  on recorded items only. An item with no `actual` yet has variance
  **unavailable, not zero**, and `actual_total_recorded` is labeled
  partial with its coverage (`items_with_actual`) until every item has an
  actual. One currency, as supplied — no conversion.
- **RSVP**: headcount sums `party_size` (default 1);
  `confirmed_headcount` = confirmed + checked_in. Capacity flags
  (`over_capacity`, `at_risk_if_maybes_confirm`, `seats_remaining`,
  `fill_pct`) need a `capacity` on the event, else unavailable. Unknown
  guest statuses are listed and counted as invited, not hidden.
- **Timeline**: overdue = open status (todo/in_progress/blocked) with
  due date before an explicit `today` (`--today`, default the real
  current date — results state which date was used). Done/cancelled
  tasks are never overdue. Bad due dates are listed in `date_errors`.
- **Run-of-show**: items sorted by start time; end time computed only
  when `duration_min` is present (else unavailable). Consecutive items
  flag `overlap`/`gap` in minutes, or `unknown_duration` when the gap
  can't be computed. Single-day schedule; multi-day events need one
  register entry per day.

## LangChain tools

`events/langchain_tools.py`: `list_events(register_path)`,
`event_budget(register_path, event_name)`, `event_rsvp(...)`,
`event_timeline(register_path, event_name, today)`,
`event_run_of_show(register_path, event_name, fmt)` — JSON strings
(Markdown for `fmt="markdown"`), wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids inventing guests,
vendors or prices, requires stating actuals coverage and the `today`
date used, and requires calling synthetic data synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m events demo` on `examples/synthetic_events.json` — **one
invented event, not a real event or guest list** (see
`examples/README.md`), with `today` fixed at 2026-03-01 so overdue flags
are reproducible. Run 2026-12-24:

- Budget: planned **4,200**, actual recorded **3,950** on 3/4 items,
  variance on recorded **+50**; over budget: Venue rental (+100, +5%);
  Decor has no actual yet (variance unavailable)
- RSVP: 11 guest records; confirmed headcount **12** of capacity 50
  (**24%** full, 38 seats left), maybe headcount 3, not over capacity
- Timeline: 5 tasks, **2 overdue** (Pay caterer deposit, Chase sponsor
  logo), 1 due today (Confirm AV setup), 3 vendors
- Run-of-show: 6 items 17:00–20:15, flags: **15-min gap** Dinner→Awards
  and **15-min overlap** Awards/Closing (both planted in the sample)

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
event lookup/ambiguity, add-event validation, planned-vs-actual math +
partial-actual coverage, missing-budget unavailability, RSVP counts/
headcount/capacity/over-capacity/no-capacity, add/set guest validation,
overdue vs fixed today + done-never-overdue + bad-date reporting,
run-of-show ordering/gap/overlap/unknown-duration, Markdown export, CLI
roundtrip + exit codes, demo, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the register JSON. No
  ticketing/RSVP/calendar/venue connectors are built or claimed; adding
  one is a separate, explicitly-approved step with its own credentials.
- Planning/tracking only: it sends no invitations, books no vendors or
  venues, and spends no money.
- Single JSON file, in-memory, no locking — don't run concurrent
  `add-*` writers. Guest contact details, if Erik puts them in the
  register, stay in that file; nothing is transmitted anywhere.

## License

MIT — see LICENSE.
