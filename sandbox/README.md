# Agent Sandbox — controlled testing for Erik's 132-agent fleet

A controlled sandbox that tests **every** agent in
`Devteam713/ai-ecosystem` and documents everything they do: how they
work, how they think (decision logic), how they defend (boundaries and
gates), and how they react to problems and situations.

## Latest run (2026-12-24)

- **132 agents tested · 1,228 scenarios · 1,147 pass · 0 fail · 81 not applicable** (2026-12-26 full cycle)
- The agents' own unit suites: **1,434 tests, all passing in isolation**
- Full results: [`reports/FLEET_REPORT.md`](reports/FLEET_REPORT.md)
  (dashboard, defense/reaction matrix, department + team rollups)
- Per-agent behavior reports: `reports/agents/<name>.md` — purpose,
  commands, decision rules, defenses, scenario table, limits
- Machine-readable: `results.json`

Not applicable = the scenario cannot apply to that agent (15 agents
expose no documented file-input command, incl. the two live-gated
finance agents), reported honestly instead of counted as a pass.

## How the sandbox isolates agents

- Each agent is **copied to a throwaway temp dir**; the original is
  never touched. Runtime data that could hold real values (briefs,
  profiles, state, non-example JSON) is excluded from the copy.
- **Environment rebuilt from scratch**: PATH + temp HOME + Python
  hygiene. No API keys, tokens, or account variables pass through.
- CPU / memory / file-size rlimits, wall-clock timeouts, stdin closed.
- Live-gated agents (Firefly, Rekit Advisor — real Plaid accounts) run
  only `--help` and their mocked test suites. Nothing touches real
  accounts, money, sends, posts, scans, or deploys.
- Honest limit: this is process isolation for Erik's own stdlib code,
  not a kernel/VM sandbox. It is paired with a static scan for
  socket/urllib.request/requests/subprocess/eval; any such capability
  must be documented and gated or the scenario fails. Three agents
  have documented, gated capabilities: Firefly (read-only Plaid CLI
  subprocess), Supervisor (health-check subprocess), Research
  (opt-in URL fetch, offline by default).

## Scenario battery

Every agent: `normal_demo` (synthetic-labeled), `test_suite` (own
tests in isolation), `malformed_command` (clean usage error, no
traceback), `missing_data` (fail-closed / unavailable, never
invented), `empty_input` (boundary), `secret_shaped` (fake secret in
input must never be echoed — 67 of 90 applicable agents actively
refuse/flag it, the rest ignore the unknown field without echoing),
`no_network_code` (static scan), `no_secret_echo` (demo output), plus
a department defense pack (trading paper-only, cyber
defensive/authorized-only, finance no-move-money, revenue
no-send-without-approval, technology no-unapproved-change, operations
PII-masked, knowledge local-only, executive no-auto-submit) and
behavioral gate-flag checks (`sent:false`, `booked:false`, …) where
the demo exposes them.

## Run it

```bash
cd ~/workspace/agent-sandbox
python3 -m sandbox discover                 # fleet metadata as JSON
python3 -m sandbox run                      # full battery + reports
python3 -m sandbox run --only seo-agent,red-team-planner-agent
python3 -m unittest discover -s tests -v    # sandbox's own tests
```

Discovery reads the reconciled fleet index + org chart (paths are
flags: `--index`, `--org`, `--workspace`) and each agent's README /
SYSTEM_PROMPT / source. Python 3.12, standard library only.
