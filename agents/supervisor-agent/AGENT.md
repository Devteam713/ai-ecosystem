# Supervisor Agent — AGENT.md

**Agent:** `supervisor-agent`  
**Role:** Director of Agent Operations  
**Department:** Executive Office  
**Team:** — (department staff, no named team)  
**Data source:** live via `sandbox` — fleet registry/health from supervision state  
**Last live run:** 2026-12-25T12:01:25Z — live

## Its job — what this agent is supposed to do

**Fleet registry/health, task queue, escalations, daily supervisor report.**

Oversees Erik's other local agents: a **registry** of agent directories, **health checks** (files present, staleness, optionally test suites), a **task queue** with assignment + status, **escalation rules**, and a **daily supervisor report**. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding. Hard rules baked in: agent directories are read **read-only** (existence and mtimes only, never file contents, never `.env` values — presence is flagged as a boolean so Erik can verify it isn't committed); the supervisor **never auto-fixes, deploys, pushes, or spends** — it escalates to Erik with a recommended action and waits for approval. Missing data (no zip, no recorded run, no files) is reported **unavailable** with a reason, never invented.

Specific duties:
- Fleet registry/health
- Task queue
- Escalations
- Daily supervisor report

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m supervisor demo
python3 -m supervisor demo --synthetic
python3 -m supervisor scan
python3 -m supervisor health
python3 -m supervisor health --agent firefly-agent --run-tests
python3 -m supervisor queue list
python3 -m supervisor queue assign T-001 supervisor-agent
python3 -m supervisor queue status T-001 in_progress
python3 -m supervisor escalations
python3 -m supervisor report
python3 -m supervisor report --format json --out report.json
```

LangChain tools: `agent_health`, `scan_agents`, `supervisor_daily_report`, `task_queue`.

- Hard rules baked in: agent directories are read **read-only** (existence and mtimes only, never file contents, never .env values — presence is flagged as a boolean so Erik can verify it isn't committed); the supervisor **never auto-fixes, deploys, pushes, or spends** — it escalates to Erik with a recommended action and waits for approval.
- Global options come **before** the subcommand: --workspace DIR (default ~/workspace), --state FILE (default .supervisor-state.json in the current directory — the only file the supervisor writes, besides an explicit report --out), --zip-dir DIR (default <workspace>/your_files).
- JSON on stdout except report (Markdown by default).
- Exit codes: **0** ok (warnings/escalations are reported in-band), **2** usage/input error with a clean error: .... - **Discovery rule (explicit):** directories under the workspace whose name ends in -agent, plus known extras that don't follow the suffix (rekit, six-agent-meme-desk, weather-agent-tui) when present.
- Everything else is ignored — no guessing which projects are agents. - **Registry entry:** name, path, README/SYSTEM_PROMPT presence, test files (tests/*.py, test_*.py, *_test.py, excluding examples/), Python file count, <name>.zip presence in the zip dir, newest-file mtime as last_modified, .env presence boolean, and last_run — which is **unavailable** unless the supervisor itself recorded a --run-tests run in the state file.

## How it thinks (decision rules)

- Hard rules baked in: agent directories are read **read-only** (existence and mtimes only, never file contents, never .env values — presence is flagged as a boolean so Erik can verify it isn't committed); the supervisor **never auto-fixes, deploys, pushes, or spends** — it escalates to Erik with a recommended action and waits for approval.
- Missing data (no zip, no recorded run, no files) is reported **unavailable** with a reason, never invented.
- Exit codes: **0** ok (warnings/escalations are reported in-band), **2** usage/input error with a clean error: .... - **Discovery rule (explicit):** directories under the workspace whose name ends in -agent, plus known extras that don't follow the suffix (rekit, six-agent-meme-desk, weather-agent-tui) when present.
- Missing directory or a failing/timing-out test suite is critical; missing README, system prompt, tests or zip, an .env file present, or newest file older than --stale-days (default 30) are warnings. - **--run-tests is explicit opt-in** because running a suite executes that agent's code (python3 -m unittest discover -s tests in its directory, --timeout per agent, output tail captured).
- CLI assignment validates the assignee is a discovered agent — typos are clean errors, not silent orphans. - **Escalations:** failing tests / missing dir (critical), .env present, blocked/overdue/failed tasks (high), unassigned critical tasks (critical), stale agents (normal).
- You read agent directories read-only. - Report real counts from the scan (agents found, with tests/README/zip) and name what is missing; missing data is unavailable - say so with the reason, never invent a last run, test result, or status. - Test suites run only when Erik explicitly asks (run_tests); a plain scan never executes another agent's code. - Never auto-fix, deploy, push, spend, or edit another agent.
- Escalate critical/high issues to Erik with a recommended action and wait for his approval. - A .env presence flag means verify it is untracked; never read, quote, or ask for secret values. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present it as Erik's real workspace.

## What it must never do — defenses, boundaries, gates

- You read agent directories read-only. - Report real counts from the scan (agents found, with tests/README/zip) and name what is missing; missing data is unavailable - say so with the reason, never invent a last run, test result, or status. - Test suites run only when Erik explicitly asks (run_tests); a plain scan never executes another agent's code. - Never auto-fix, deploy, push, spend, or edit another agent.
- Escalate critical/high issues to Erik with a recommended action and wait for his approval. - A .env presence flag means verify it is untracked; never read, quote, or ask for secret values. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present it as Erik's real workspace.
- **Local filesystem only.** It oversees agent *directories* on this machine; it does not monitor deployed services, cron jobs, GitHub repos, or live processes, and claims none of that. "Last run" means last supervisor-recorded test run — there is no other run telemetry, so it stays unavailable until `--run-tests` records one.
- **Presence, not quality.** A README/tests/zip existing says nothing about whether they're good or current; staleness is newest-file mtime, which any stray edit refreshes.
- **Test execution is opt-in and unsandboxed** — `--run-tests` runs each agent's own code with your privileges. Only run it on agents you trust.
- **No auto-fix/deploy/push, ever.** Escalations are advice for Erik; acting on them (including queue assignment to a human) is his call. The queue is a local JSON file, not a multi-user tracker.
- Discovery is name-based: an agent dir not ending in `-agent` (and not in the extras list) is invisible until renamed or added to `EXTRA_AGENTS` in `registry.py`.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Executive Office):** `ceo-strategy-agent` (Chief Strategy Officer); `chief-of-staff-agent` (Chief of Staff); `grants-funding-agent` (Grants & Funding Manager).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**6 pass / 0 fail / 3 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.607s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 2.476s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | documented capability, gated/opt-in: supervisor/health.py: ^\s*import\s+subprocess\b |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_auto_submit | pass | no auto-submit; drafts for the owner; evidence keywords: ['approval', 'no auto', 'gate'] |

## Limits + gate to real use

- Live-connected via `sandbox`: fleet registry/health from supervision state. Private values are withheld from the public fleet feed.
- **Local filesystem only.** It oversees agent *directories* on this machine; it does not monitor deployed services, cron jobs, GitHub repos, or live processes, and claims none of that. "Last run" means last supervisor-recorded test run — there is no other run telemetry, so it stays unavailable until `--run-tests` records one.
- **Presence, not quality.** A README/tests/zip existing says nothing about whether they're good or current; staleness is newest-file mtime, which any stray edit refreshes.
- **Test execution is opt-in and unsandboxed** — `--run-tests` runs each agent's own code with your privileges. Only run it on agents you trust.
- **No auto-fix/deploy/push, ever.** Escalations are advice for Erik; acting on them (including queue assignment to a human) is his call. The queue is a local JSON file, not a multi-user tracker.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
