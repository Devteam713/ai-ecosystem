# Supervisor Agent

Oversees Erik's other local agents: a **registry** of agent directories,
**health checks** (files present, staleness, optionally test suites),
a **task queue** with assignment + status, **escalation rules**, and a
**daily supervisor report**. Python 3.12, standard library only; no
database, no connectors, no network. Original code, no vendor branding.

Hard rules baked in: agent directories are read **read-only** (existence
and mtimes only, never file contents, never `.env` values — presence is
flagged as a boolean so Erik can verify it isn't committed); the
supervisor **never auto-fixes, deploys, pushes, or spends** — it
escalates to Erik with a recommended action and waits for approval.
Missing data (no zip, no recorded run, no files) is reported
**unavailable** with a reason, never invented.

## Quick start

```bash
cd ~/workspace/supervisor-agent
python3 -m supervisor demo                     # REAL scan of ~/workspace (read-only)
python3 -m supervisor demo --synthetic         # labeled synthetic sample workspace
python3 -m supervisor scan                     # registry JSON
python3 -m supervisor health                   # health, no test execution
python3 -m supervisor health --agent firefly-agent --run-tests   # opt-in: executes its suite
python3 -m supervisor --state ~/workspace/supervisor-agent/.supervisor-state.json \
  queue add "Review stale agents" --assignee supervisor-agent --priority high
python3 -m supervisor queue list
python3 -m supervisor queue assign T-001 supervisor-agent
python3 -m supervisor queue status T-001 in_progress
python3 -m supervisor escalations
python3 -m supervisor report                   # Markdown daily report
python3 -m supervisor report --format json --out report.json
python3 -m unittest discover -s tests -v       # 13 tests
```

Global options come **before** the subcommand: `--workspace DIR`
(default `~/workspace`), `--state FILE` (default
`.supervisor-state.json` in the current directory — the only file the
supervisor writes, besides an explicit `report --out`), `--zip-dir DIR`
(default `<workspace>/your_files`). JSON on stdout except `report`
(Markdown by default). Exit codes: **0** ok (warnings/escalations are
reported in-band), **2** usage/input error with a clean `error: ...`.

## How it works

```
registry.py    discovery + per-agent entry (read-only)
health.py      checks + optional test-suite execution
state.py       task queue + recorded runs (the only write)
escalation.py  rules -> escalations for Erik (no auto-fix)
report.py      daily report assembly + Markdown
cli.py         argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules + SYSTEM_PROMPT
```

- **Discovery rule (explicit):** directories under the workspace whose
  name ends in `-agent`, plus known extras that don't follow the suffix
  (`rekit`, `six-agent-meme-desk`, `weather-agent-tui`) when present.
  Everything else is ignored — no guessing which projects are agents.
- **Registry entry:** name, path, README/SYSTEM_PROMPT presence, test
  files (`tests/*.py`, `test_*.py`, `*_test.py`, excluding `examples/`),
  Python file count, `<name>.zip` presence in the zip dir, newest-file
  mtime as `last_modified`, `.env` presence boolean, and `last_run` —
  which is **unavailable** unless the supervisor itself recorded a
  `--run-tests` run in the state file. Walks prune `.git`,
  `node_modules`, `__pycache__`, venvs and build dirs, capped at 5,000
  files per agent (`scan_truncated` says if the cap hit).
- **Health:** `healthy` / `warning` / `critical`. Missing directory or a
  failing/timing-out test suite is critical; missing README, system
  prompt, tests or zip, an `.env` file present, or newest file older
  than `--stale-days` (default 30) are warnings.
- **`--run-tests` is explicit opt-in** because running a suite executes
  that agent's code (`python3 -m unittest discover -s tests` in its
  directory, `--timeout` per agent, output tail captured). A plain scan
  or health check never executes anything. Results are recorded as
  `last_run` in the state file.
- **Task queue:** persisted in the state file (atomic write), ids
  `T-001…`, priorities `low|normal|high|critical`, statuses
  `pending|in_progress|blocked|done|failed`, optional ISO due date,
  full assignment/status history. CLI assignment validates the assignee
  is a discovered agent — typos are clean errors, not silent orphans.
- **Escalations:** failing tests / missing dir (critical), `.env`
  present, blocked/overdue/failed tasks (high), unassigned critical
  tasks (critical), stale agents (normal). Every escalation carries
  `requires_erik_approval: true` and `auto_fix: false`.
- **Daily report:** registry + health + queue summaries, missing
  tests/README/zip lists, escalations, and a per-agent table.

## LangChain tools

`supervisor/langchain_tools.py`: `scan_agents(workspace)`,
`agent_health(workspace, stale_days=30)` (never executes tests),
`supervisor_daily_report(workspace, state_path)`,
`task_queue(state_path)` — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires real counts, naming
what's missing, approval before any fix/deploy, and calling synthetic
data synthetic.

## Demo (real run, 2026-12-24)

`python3 -m supervisor demo` scanned Erik's actual `~/workspace`
read-only (snapshot ~09:26 CST while other agents were still being
built in parallel, so counts shift as they finish; rerun for current state):

- **37 agents found** (34 `-agent` dirs + `rekit`, `six-agent-meme-desk`,
  `weather-agent-tui`)
- With tests **31/37**, README **32/37**, SYSTEM_PROMPT **23/37**,
  zip in `your_files/` **24/37**, `.env` present **0/37**
- Health: **21 healthy, 16 warning, 0 critical** (stale threshold 30d,
  tests not executed)
- Missing tests: `ai-chat-agent`, `backtesting-agent`,
  `research-agent`, `search-agent`, `sentinial-x-security-agent`,
  `weather-agent-tui`
- Stale escalations (normal): `ads-agent` (43.7d), `ai-chat-agent`
  (62.1d), `sentenial-x-omni-agent`, `sentenial-x-security-agent`
- `sentinial-x-security-agent` is an empty directory — its
  `last_modified` is honestly unavailable, not a fabricated date

`demo --synthetic` runs the same pipeline on the bundled labeled sample
(`examples/synthetic-workspace/`: 2 synthetic agents, 1 with tests) —
sample data, never Erik's real counts.

## Testing

13 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
discovery rule (suffix + extras + exclusions), registry counts and
missing→unavailable, missing-dir critical, healthy/warning health,
staleness via backdated mtimes, `--run-tests` pass/fail on fixture
agents, `.env` flagged without its contents ever appearing, queue
lifecycle + persistence + validation errors, escalation rules
(critical-unassigned/blocked/overdue, approval always required), daily
report + Markdown + no-state queue unavailable, every CLI path incl.
exit codes and unknown-assignee error, synthetic demo labeling,
LangChain tools as plain functions.

## Honest limits / gates

- **Local filesystem only.** It oversees agent *directories* on this
  machine; it does not monitor deployed services, cron jobs, GitHub
  repos, or live processes, and claims none of that. "Last run" means
  last supervisor-recorded test run — there is no other run telemetry,
  so it stays unavailable until `--run-tests` records one.
- **Presence, not quality.** A README/tests/zip existing says nothing
  about whether they're good or current; staleness is newest-file mtime,
  which any stray edit refreshes.
- **Test execution is opt-in and unsandboxed** — `--run-tests` runs each
  agent's own code with your privileges. Only run it on agents you trust.
- **No auto-fix/deploy/push, ever.** Escalations are advice for Erik;
  acting on them (including queue assignment to a human) is his call.
  The queue is a local JSON file, not a multi-user tracker.
- Discovery is name-based: an agent dir not ending in `-agent` (and not
  in the extras list) is invisible until renamed or added to
  `EXTRA_AGENTS` in `registry.py`.

## License

MIT — see LICENSE.
