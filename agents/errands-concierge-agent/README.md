# Errands / Concierge Agent

Errand/task queue with priority + due dates, shopping list with a
budget estimate from **supplied** prices, appointment booking drafts
(approval-gated, `booked: false` always — no auto-book), and recurring
errands — over a JSON file **you supply**. Python 3.12, standard
library only; no database, no connectors, no network. Original code,
no vendor branding.

Nothing here books appointments, places orders, or fetches live
prices, or claims to. Appointment entries are drafts for Erik to
approve and book/confirm himself; even if input claims `booked: true`
the output overrides it to `false` with a warning. The bundled example
is labeled synthetic everywhere and is not Erik's real list.

## Quick start

```bash
cd ~/workspace/errands-concierge-agent
python3 -m errandsagent demo
python3 -m errandsagent summary      path/to/errands.json
python3 -m errandsagent queue        path/to/errands.json --window-days 7
python3 -m errandsagent shopping     path/to/errands.json
python3 -m errandsagent appointments path/to/errands.json
python3 -m errandsagent recurring    path/to/errands.json
python3 -m errandsagent report       path/to/errands.json   # Markdown
python3 -m unittest discover -s tests -v
```

JSON on stdout except `report` (Markdown by default; `--format json`,
`--out file`). `--as-of YYYY-MM-DD` overrides the file's `as_of`.
Exit codes: **0** ok (unavailable values reported in-band), **2**
usage/input error.

## Input schema

```jsonc
{
  "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
  "errands": [{"title", "priority": "high|medium|low", "due",
               "status": "open|done|deferred", "category",
               "recurring_days", "last_done", "notes"}],
  "shopping": [{"item", "qty", "unit_price", "store", "bought"}],
  "appointments": [{"title", "provider", "proposed_date",
                    "proposed_time", "notes"}]   // drafts; booked always false
}
```

Every section is optional; empty sections are labeled, never filled in.

## Definitions (and their limits)

- **Queue**: open errands sorted priority (high → low), then due date;
  overdue / due_soon (default 7-day window) / ok / unavailable when no
  due date was supplied. Done/deferred are listed separately.
- **Shopping estimate**: `qty × unit_price` from prices Erik supplied.
  Any unpriced item → budget estimate **unavailable** with the known
  subtotal (and known remaining, excluding bought) labeled as such.
  No live prices are fetched; the estimate is only as good as the
  supplied prices.
- **Appointment drafts**: `status: draft`, `booked: false`,
  `approval_required: true` on every entry, unconditionally.
- **Recurring**: next due is the current due date while open, or
  `last_done + recurring_days` once done/recorded.

Design invariant: **coverage before conclusions, missing = unavailable,
drafts only — never auto-book or auto-buy.**

## LangChain tools

`errandsagent/langchain_tools.py`: `errands_summary(path, as_of="")`,
`errand_queue(path, as_of="", window_days=7)`,
`shopping_estimate(path, as_of="")` — JSON strings, `@tool`-wrapped
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires booked-always-false,
supplied-prices-only estimates, and labeling synthetic data.

## Demo (real run on labeled synthetic data)

`python3 -m errandsagent demo` on `examples/synthetic_errands.json` —
**invented list, not Erik's errands** (fixed as-of 2026-12-24).
Queue: 4 open (1 overdue), 1 done; high-priority overdue prescription first, low-priority stamps last. Shopping: budget estimate unavailable (one unpriced item), known subtotal 13.50, known remaining 11.00. Appointment drafts: 1, booked 0. Recurring: trash due Dec 24, plants next Dec 31.

## Honest limits / gates

- **Real data gate:** Erik supplies the errands JSON. No calendar,
  store, delivery or booking connectors are built or claimed.
- Drafts/estimates only: booking, ordering and paying are Erik's
  explicit, per-item approvals outside this agent.
- Single-file, in-memory: right-sized for one person's errands.

## License

MIT — see LICENSE.
