# Family Coordinator Agent

Family events calendar register (with annual recurrence), gift tracker
(occasion/budget/spent/status), contact-cadence reminders, and family
notes — over a JSON file **you supply, local only**. Python 3.12,
standard library only; no database, no connectors, no network.
Original code, no vendor branding.

The gate to real data is explicit: **Erik supplies the family JSON**
(copy `examples/synthetic_family.json`'s shape, drop the `_label`).
Nothing here sends messages, buys gifts, or syncs a calendar, or claims
to; reminders are drafts and both sending and buying need Erik's
explicit approval for the exact recipient/item. The bundled example
names are labeled synthetic everywhere they appear. Phone numbers and
emails are **masked** in every output; the Markdown report uses
initials and omits note text.

## Quick start

```bash
cd ~/workspace/family-coordinator-agent
python3 -m familycoord demo
python3 -m familycoord summary  path/to/family.json
python3 -m familycoord events   path/to/family.json --window-days 30
python3 -m familycoord gifts    path/to/family.json
python3 -m familycoord contacts path/to/family.json --window-days 14
python3 -m familycoord notes    path/to/family.json
python3 -m familycoord report   path/to/family.json   # Markdown, PII masked
python3 -m unittest discover -s tests -v
```

JSON on stdout except `report` (Markdown by default; `--format json`,
`--out file`). `--as-of YYYY-MM-DD` overrides the file's `as_of`.
Exit codes: **0** ok (unavailable values reported in-band), **2**
usage/input error with a clean `error: ...` on stderr.

## Input schema

```jsonc
{
  "_label": "SYNTHETIC ...", "as_of": "2026-12-24",
  "events":   [{"title", "person", "date", "recurrence": "annual", "location"}],
  "gifts":    [{"person", "occasion", "date", "budget", "spent",
                "status": "idea|bought|wrapped|given"}],
  "contacts": [{"name", "relation", "cadence_days", "last_contact",
                "phone", "email"}],          // phone/email masked in output
  "notes":    [{"person", "date", "text"}]   // text local-only, not in report
}
```

Every section is optional; empty sections are labeled, never filled in.

## Definitions (and their limits)

- **Events**: annual events roll to their next occurrence on/after the
  as-of date (Feb 29 → Feb 28 in non-leap years); one-off past events
  stay `past`. `upcoming` = within the window (default 30 days).
- **Gifts**: budget/spent totals are **unavailable** when any gift is
  missing that figure, with the known subtotal labeled as such; a
  partial sum is never presented as the total. A gift whose date passed
  with status other than `given` is flagged `overdue_not_given`.
- **Contact cadence**: next due = `last_contact + cadence_days`;
  overdue / due_soon (default 14-day window) / ok / unavailable when
  either input is missing. Reminders are drafts (`message_sent: false`,
  `approval_required: true`) — this agent never contacts anyone.
- **Notes**: stored and counted; note text appears only in the local
  JSON `notes`/`summary` output you requested, never in the masked
  Markdown report.

Design invariant: **coverage before conclusions, missing = unavailable.**

## LangChain tools

`familycoord/langchain_tools.py`: `family_summary(path, as_of="")`,
`contact_reminders(path, as_of="", window_days=14)`,
`gift_tracker(path, as_of="")` — JSON strings, `@tool`-wrapped when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires citing coverage,
masking PII, draft-only reminders, and labeling synthetic data.

## Demo (real run on labeled synthetic data)

`python3 -m familycoord demo` on `examples/synthetic_family.json` —
**invented family, not Erik's records** (fixed as-of 2026-12-24).
Events: 3 upcoming in 30d (dinner Dec 28, anniversary Dec 30, cousin birthday rolls to 2027-01-10), 1 past. Gifts: budget total 180.00, spent total unavailable (one gift missing spent), known spent subtotal 70.00, 1 overdue-not-given. Contacts: 1 overdue, 1 due soon, 1 unavailable (no last_contact).

## Honest limits / gates

- **Real data gate:** Erik supplies the family JSON. No calendar,
  messaging, or shopping connectors are built or claimed.
- Local only: keep the real JSON out of git/cloud unless Erik chooses
  otherwise; it contains family PII even though outputs mask it.
- Tracking only: no message sending, gift purchasing, or reminders/
  notifications are performed.
- Single-file, in-memory: right-sized for one family.

## License

MIT — see LICENSE.
