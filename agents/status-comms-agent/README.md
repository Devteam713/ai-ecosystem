# Status Comms Agent

Status-page update **DRAFTS** (investigating / identified / monitoring /
resolved), customer impact summary and update-cadence tracker — over an
incident record **you supply** (JSON). Python 3.12, standard library
only. **Nothing is ever posted or sent**: there is no posting feature.
Missing data is **unavailable**, never estimated. Original code, no
vendor branding.

**Approval gate:** every draft carries `posted: false`. `ready_to_post`
is true only with a **named approver** *and* explicit `approved: true`
in the record; without a named approver a draft can never be ready —
and even then, a human posts it elsewhere, not this tool.

**SRE boundary:** no infra changes, restarts or rollbacks without
explicit authorization; a fix/rollback is only ever described if the
supplied record says it happened. No invented telemetry: counts, ETAs
and causes not supplied are unavailable, never promised to customers.

The gate to real comms is explicit: **Erik supplies the incident JSON**
(status, services, impact, updates, cadence) and names the approver.
Bundled examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/status-comms-agent
python3 -m statuscomms demo
python3 -m statuscomms draft   incident.json [--status monitoring] [--approver "Name"]
python3 -m statuscomms impact  incident.json
python3 -m statuscomms cadence incident.json [--as-of 2026-12-20T16:20:00Z]
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).
An invalid/missing status is an error, never guessed.

## What each command does (and its limits)

- **draft**: headline + body per lifecycle stage from supplied services,
  message, impact and `next_update_at` only. Missing fields say
  unavailable and warn. Approval gate as above.
- **impact**: per-service states (operational / degraded /
  partial_outage / outage / maintenance, aliases normalized, unknown
  flagged), worst supplied state (labeled heuristic ordering),
  affected customers / regions / features / duration **only** if
  supplied — otherwise unavailable, never estimated.
- **cadence**: gaps between supplied timestamped updates vs supplied
  `cadence_minutes` (never invented; absent → overdue unavailable),
  next-update due time and overdue flag vs `--as-of` / record `as_of` /
  now (UTC). A resolved incident closes the cadence.

## LangChain tools

`statuscomms/langchain_tools.py`: `status_update_draft`,
`customer_impact`, `update_cadence` — JSON strings, `@tool`-wrapped
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT.md` carries the approval gate and SRE boundary.

## Demo (synthetic)

`python3 -m statuscomms demo` on the synthetic example (**synthetic
sample data**, rerun 2026-12-24): drafts for all four statuses, every
one `posted: false` and not ready (no approver supplied); impact worst
supplied state partial_outage, affected customers unavailable (not
supplied), duration 90.0 minutes from supplied timestamps; cadence
gaps 45.0 min (exceeded the 30-min cadence) and 25.0 min, next update
due 15:50Z, not overdue at the record's 15:45Z as-of. 16 tests, all
passing.

## Honest limits / gates

- No status-page, paging, chat or email connector is built or claimed;
  posting is a human step gated on the named approver.
- Draft wording is a template over supplied fields, not a substitute
  for the incident commander's judgment.
- Cadence/impact quality is whatever the supplied record says.

## License

MIT — see LICENSE.
