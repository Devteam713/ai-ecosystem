# Home Security Agent — AGENT.md

**Agent:** `home-security-agent`  
**Role:** Home Security Coordinator  
**Department:** Legal, Risk & Security (General Counsel / CISO org)  
**Team:** Personal Life Team  
**Data source:** supplied — physical register; no camera access by design  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Physical security register (locks/cameras/lights/alarm/sensors), hardening checklist runs, incident log, maintenance reminders (Personal Life Team).**

Physical security register (locks / cameras / lights / alarm / sensors — inventory + status), home-hardening checklist runs, incident / observation log, and maintenance / battery reminders — over a JSON file **you supply**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding. **No camera access, ever.** Camera entries are inventory plus the status Erik recorded after checking in person. This agent has no feeds, no stream URLs, no credentials, no device control, and no surveillance of other people — input carrying `feed_url` / `stream_url` / `rtsp_url` / `password` / `pin` / `alarm_code`-style fields is **rejected at validation**. The bundled example is labeled synthetic everywhere and is not Erik's home.

Specific duties:
- Physical security register (locks/cameras/lights/alarm/sensors)
- Hardening checklist runs
- Incident log
- Maintenance reminders (Personal Life Team)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m homesec demo
python3 -m homesec maintenance path/to/security.json --window-days 30
```

LangChain tools: `checklist_status`, `maintenance_reminders`, `security_summary`.

- Physical security register (locks / cameras / lights / alarm / sensors — inventory + status), home-hardening checklist runs, incident / observation log, and maintenance / battery reminders — over a JSON file **you supply**.
- This agent has no feeds, no stream URLs, no credentials, no device control, and no surveillance of other people — input carrying feed_url / stream_url / rtsp_url / password / pin / alarm_code-style fields is **rejected at validation**.
- JSON on stdout except report (Markdown by default; --format json, --out file). --as-of YYYY-MM-DD overrides the file's as_of.
- Exit codes: **0** ok (unavailable values reported in-band), **2** usage/input error.
- Every section is optional. **Never put alarm codes, PINs, passwords or stream URLs in this file** — validation rejects those field names, and the real file should stay local regardless (it maps your home's security posture). - **Inventory**: counts by status/type; days_since_checked shows how stale each recorded status is.

## How it thinks (decision rules)

- Exit codes: **0** ok (unavailable values reported in-band), **2** usage/input error.
- A status is only as good as the last in-person check — unknown/missing is reported, never upgraded. - **Checklist**: latest run's done/total score and open items; no run with items → score unavailable. - **Incidents**: user-recorded observations, open vs resolved.
- This agent does not detect, verify, or investigate incidents. - **Maintenance/battery**: reminders merge asset battery_due / next_maintenance with the maintenance list (last_done + interval_days when no explicit next_due); overdue / due_soon (default 30 days) / ok / unavailable.
- Design invariant: **coverage before conclusions, missing = unavailable, register only — no feeds, no control.** homesec/langchain_tools.py: security_summary(path, as_of=""), maintenance_reminders(path, as_of="", window_days=30), checklist_status(path, as_of="") — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.
- Maintenance: 2 overdue, 1 due soon, 1 ok. - **Real data gate:** Erik supplies the security JSON from his own in-person checks.
- Statuses are as the user recorded them after checking in person; say when last_checked is stale or missing instead of claiming a device works. - Missing dates are unavailable with a reason; never invent check results, incidents, or battery levels. - Synthetic/example data must be called synthetic every time it is quoted.

## What it must never do — defenses, boundaries, gates

- You keep a physical-security register (locks, cameras, lights, alarm, sensors), hardening checklist runs, an incident/observation log, and maintenance/battery reminders from a JSON file the user supplies. - NO camera access, ever: no feeds, no stream URLs, no credentials, no device control, and no surveillance of other people.
- Camera entries are inventory + user-recorded status only.
- Statuses are as the user recorded them after checking in person; say when last_checked is stale or missing instead of claiming a device works. - Missing dates are unavailable with a reason; never invent check results, incidents, or battery levels. - Synthetic/example data must be called synthetic every time it is quoted.
- **Inventory**: counts by status/type; `days_since_checked` shows how stale each recorded status is. A status is only as good as the last in-person check — `unknown`/missing is reported, never upgraded.
- **Checklist**: latest run's done/total score and open items; no run with items → score unavailable.
- **Incidents**: user-recorded observations, open vs resolved. This agent does not detect, verify, or investigate incidents.
- **Maintenance/battery**: reminders merge asset `battery_due` / `next_maintenance` with the maintenance list (`last_done + interval_days` when no explicit `next_due`); overdue / due_soon (default 30 days) / ok / unavailable.
- **Real data gate:** Erik supplies the security JSON from his own in-person checks. No camera/alarm/smart-home connectors are built or claimed; adding any would be a separate, explicitly-approved step — and feed access is out of scope for this agent by design.
- Register only: no monitoring, alerting, device control, or surveillance. For an actual emergency, call local emergency services.
- Single-file, in-memory: right-sized for one home.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Personal Life Team):** `career-agent` (Career Manager); `errands-concierge-agent` (Errands / Concierge Coordinator); `family-coordinator-agent` (Family Coordinator).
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
| normal_demo | pass | exit=0 0.599s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=10 1.081s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read sandbox-missing-file.json: No such file or directory |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['local', 'approval', 'never'] |

## Limits + gate to real use

- **Supplied-data only:** physical register; no camera access by design. Real use = Erik supplies the exports/records named in the README.
- **Inventory**: counts by status/type; `days_since_checked` shows how stale each recorded status is. A status is only as good as the last in-person check — `unknown`/missing is reported, never upgraded.
- **Checklist**: latest run's done/total score and open items; no run with items → score unavailable.
- **Incidents**: user-recorded observations, open vs resolved. This agent does not detect, verify, or investigate incidents.
- **Maintenance/battery**: reminders merge asset `battery_due` / `next_maintenance` with the maintenance list (`last_done + interval_days` when no explicit `next_due`); overdue / due_soon (default 30 days) / ok / unavailable.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
