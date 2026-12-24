# Home Agent

Household inventory (item/room/value/warranty), maintenance schedule
with due alerts, bills/subscriptions tracker with due alerts and a
monthly total, warranty register with expiry alerts, and a chore
rotation scheduler with a completion log — over a JSON file **you
supply**. Python 3.12, standard library only; no database, no connectors,
no network. Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies the home JSON**
(copy `examples/synthetic_home.json`'s shape, drop the `_label`).
Nothing here pays bills, controls smart-home devices or connects to a
bank/utility, or claims to; the bundled example data is labeled
synthetic everywhere it appears. Serial and account numbers are
**masked** (last 4) in every output, including the Markdown report.

## Quick start

```bash
cd ~/workspace/home-agent
python3 -m homeagent demo                              # labeled synthetic sample
python3 -m homeagent summary     path/to/home.json     # everything, JSON
python3 -m homeagent inventory   path/to/home.json --room kitchen
python3 -m homeagent maintenance path/to/home.json --alerts-only
python3 -m homeagent bills       path/to/home.json --window-days 14
python3 -m homeagent warranties  path/to/home.json --alerts-only
python3 -m homeagent chores      path/to/home.json --days 14
python3 -m homeagent report      path/to/home.json     # Markdown
python3 -m unittest discover -s tests -v               # 14 tests
```

JSON on stdout except `report` (Markdown by default; `--format json`,
`--out file`). `--as-of YYYY-MM-DD` overrides the file's `as_of`
(default today). Exit codes: **0** ok (unavailable values are reported
in-band, not errors), **2** usage/input error with a clean
`error: ...` on stderr.

## Input schema

```jsonc
{
  "_label": "SYNTHETIC ...",          // optional, echoed in outputs
  "as_of": "2026-12-24",              // optional; --as-of overrides
  "inventory": [{"id", "name", "room", "value", "purchase_date",
                 "warranty_expires", "serial_number"}],
  "maintenance": [{"task", "area", "last_done", "interval_days",
                   "next_due"}],
  "bills": [{"name", "amount",
             "frequency": "weekly|monthly|quarterly|semiannual|annual",
             "due_day": 1-31, "next_due", "autopay", "account_number"}],
  "warranties": [{"item", "provider", "expires", "coverage"}],
  "people": ["Alex", "Sam"],
  "chores": [{"name", "interval_days", "start_offset_days"}],
  "chore_log": [{"chore", "person", "date", "done"}]
}
```

Every section is optional. Warranties also derive from inventory items
carrying `warranty_expires` (the register merges both sources and labels
each entry's source).

## Definitions (and their limits)

- **Inventory value**: total + value-by-room. Any item without a value →
  grand total **unavailable**, with the **known subtotal** shown labeled
  as such; a partial sum is never presented as the total. Values are as
  supplied — no depreciation or appraisal model.
- **Maintenance status**: next due is the explicit `next_due`, else
  `last_done + interval_days`. Overdue / due_soon (default 30-day
  window) / ok / unavailable when neither can be computed.
- **Bills**: next due is the explicit `next_due` when supplied (a past
  date is **overdue**), else the next occurrence of `due_day` on/after
  the as-of date, clamped to month end (`due_day: 31` → Feb 28). The
  due_day basis **assumes prior occurrences were paid** and says so in
  the output (`next_due_basis`). Monthly total converts each frequency
  to a monthly equivalent (weekly ×52/12, quarterly ÷3, semiannual ÷6,
  annual ÷12); a bill missing amount or a known frequency makes the
  total unavailable with the known subtotal labeled. Unknown frequency
  strings are a clean input error, not a guess.
- **Warranties**: expired / expiring_soon (default 30-day window) /
  active, from both the `warranties` list and inventory expiry dates.
- **Chore rotation**: chore *i*, occurrence *k* is assigned to
  `people[(i + k) % len(people)]` — consecutive occurrences rotate and
  different chores start on different people. Occurrences fall every
  `interval_days` from start + `start_offset_days` (default offset =
  chore index, staggering same-interval chores). No people, or a chore
  with no interval, → that schedule is unavailable/skipped with the
  reason; assignments are never invented.
- **Completion log**: done/logged rate overall, per person and per
  chore. The rate covers **logged entries only**; unlogged chores count
  neither way.

## Architecture

```
home JSON ─▶ ingest.py      load/validate, masking, coverage
             ├─ inventory.py inventory totals + warranty register
             ├─ schedule.py  maintenance alerts + bills/monthly total
             ├─ chores.py    rotation scheduler + completion summary
             └─ report.py    summary assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  3 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py / LEARNING.md  fleet learning-loop feedback hook
```

Design invariant: **coverage before conclusions, missing = unavailable.**
Every output carries the as-of date, section counts and the data label;
a value whose inputs are absent returns
`{"value": null, "available": false, "reason": "..."}`.

## LangChain tools

`homeagent/langchain_tools.py`: `home_summary(path, as_of="")`,
`bill_alerts(path, as_of="", window_days=14)`,
`chore_rotation(path, start="", days=14)` — JSON strings, wrapped with
`@tool` when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage,
stating the due_day assumption, labeling synthetic data, and keeping
serial/account numbers masked.

## Demo (real run on labeled synthetic data)

`python3 -m homeagent demo` on `examples/synthetic_home.json` —
**invented household, not Erik's or any real home's records** (fixed
as-of 2026-12-24). Rerun 2026-12-24:

- 5 inventory items; total value unavailable (drill has no value),
  known subtotal **4,550.00** (kitchen 1,800 / laundry 900 /
  living room 1,850)
- Maintenance: 1 overdue (gutters, −57 days), 1 due_soon (HVAC filter,
  due that day), 1 ok, 1 unavailable (no schedule supplied)
- Bills monthly total **355.00** (annualized 4,260.00): electric 140 +
  internet 70 + streaming 15 + insurance 1,200/yr→100 + gym 90/qtr→30;
  streaming overdue (−4 days), electric/internet/gym due within 14 days
- Warranties: 1 expired (washer), 2 expiring soon (HVAC 12 days,
  fridge 22 days), 1 active (TV)
- Chores, 14 days: 21 assignments, exactly 7 each for Alex/Sam/Jordan;
  completion log 5/6 done (**83.3%**)

## Testing

14 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
inventory totals/masking/room filter, warranty merge + counts,
maintenance statuses, bills monthly-equivalent math + alerts + due_day
month-end clamping + missing-amount unavailability + unknown-frequency
error, chore rotation balance/order, no-people unavailability,
completion rates, validation errors, every CLI subcommand + exit codes,
demo on the synthetic example, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the home JSON. No bank/utility/
  smart-home connectors are built or claimed; adding one is a separate,
  explicitly-approved step with its own credentials.
- Tracking only: no bill payment, shopping, reminders/notifications,
  insurance valuation advice, or home automation.
- One currency, calendar-day granularity; bill amounts are as supplied
  (variable bills like electric are whatever figure you record — the
  monthly total is only as good as those inputs).
- Single-file, in-memory: right-sized for one household, not a property
  management platform.

## License

MIT — see LICENSE.
