# Home Security Agent

Physical security register (locks / cameras / lights / alarm / sensors
— inventory + status), home-hardening checklist runs, incident /
observation log, and maintenance / battery reminders — over a JSON
file **you supply**. Python 3.12, standard library only; no database,
no connectors, no network. Original code, no vendor branding.

**No camera access, ever.** Camera entries are inventory plus the
status Erik recorded after checking in person. This agent has no
feeds, no stream URLs, no credentials, no device control, and no
surveillance of other people — input carrying `feed_url` / `stream_url`
/ `rtsp_url` / `password` / `pin` / `alarm_code`-style fields is
**rejected at validation**. The bundled example is labeled synthetic
everywhere and is not Erik's home.

## Quick start

```bash
cd ~/workspace/home-security-agent
python3 -m homesec demo
python3 -m homesec summary     path/to/security.json
python3 -m homesec inventory   path/to/security.json
python3 -m homesec checklist   path/to/security.json
python3 -m homesec incidents   path/to/security.json
python3 -m homesec maintenance path/to/security.json --window-days 30
python3 -m homesec report      path/to/security.json   # Markdown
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
  "assets": [{"name", "type": "lock|camera|light|alarm|sensor|other",
              "location", "status": "ok|offline|needs_attention|unknown",
              "installed", "last_checked", "battery_pct",
              "battery_due", "next_maintenance"}],
  "checklist_runs": [{"date", "items": [{"item", "done"}]}],
  "incidents": [{"date", "type", "description", "resolved"}],
  "maintenance": [{"task", "last_done", "interval_days", "next_due"}]
}
```

Every section is optional. **Never put alarm codes, PINs, passwords or
stream URLs in this file** — validation rejects those field names, and
the real file should stay local regardless (it maps your home's
security posture).

## Definitions (and their limits)

- **Inventory**: counts by status/type; `days_since_checked` shows how
  stale each recorded status is. A status is only as good as the last
  in-person check — `unknown`/missing is reported, never upgraded.
- **Checklist**: latest run's done/total score and open items; no run
  with items → score unavailable.
- **Incidents**: user-recorded observations, open vs resolved. This
  agent does not detect, verify, or investigate incidents.
- **Maintenance/battery**: reminders merge asset `battery_due` /
  `next_maintenance` with the maintenance list (`last_done +
  interval_days` when no explicit `next_due`); overdue / due_soon
  (default 30 days) / ok / unavailable.

Design invariant: **coverage before conclusions, missing = unavailable,
register only — no feeds, no control.**

## LangChain tools

`homesec/langchain_tools.py`: `security_summary(path, as_of="")`,
`maintenance_reminders(path, as_of="", window_days=30)`,
`checklist_status(path, as_of="")` — JSON strings, `@tool`-wrapped when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids camera access and
requires citing coverage/staleness and labeling synthetic data.

## Demo (real run on labeled synthetic data)

`python3 -m homesec demo` on `examples/synthetic_security.json` —
**invented register, not Erik's home** (fixed as-of 2026-12-24).
Inventory: 2 ok / 1 offline (alarm) / 1 needs_attention (camera, inventory only) / 1 unknown. Latest checklist 3/4 = 75.0%, open item: alarm armed at night. Incidents: 1 open, 1 resolved. Maintenance: 2 overdue, 1 due soon, 1 ok.

## Honest limits / gates

- **Real data gate:** Erik supplies the security JSON from his own
  in-person checks. No camera/alarm/smart-home connectors are built
  or claimed; adding any would be a separate, explicitly-approved
  step — and feed access is out of scope for this agent by design.
- Register only: no monitoring, alerting, device control, or
  surveillance. For an actual emergency, call local emergency services.
- Single-file, in-memory: right-sized for one home.

## License

MIT — see LICENSE.
