# Changelog

All notable changes to this repository. Dates are America/Chicago.
This project does not use semantic versioning yet; `main` is the only
supported branch.

## 2026-12-25

- Repository made **public** after a full secret/personal-data audit
  (tree + history clean; local paths scrubbed; personal specifics
  generalized).
- **Public live feed** `sandbox/fleet-live.json` published and wired to
  regenerate after each training/supervision cycle; dashboard polls it.
- **Live-connectors audit:** 27 agents live-connected (read-only),
  29 gated on owner connection/approval, 49 supplied-data only — labeled
  per agent in the feed, nothing faked.
- **Per-agent `AGENT.md` job files** for all 105 agents: what each is
  supposed to do, must-never-do, handoffs, data status, scenario results.
- Project Memory Agent upgraded (hybrid retrieval, gap/budget advisors,
  drift sync, lifecycle demo: design → merge-ready with context).
- Docs overhaul: README, CONTRIBUTING, CODE_OF_CONDUCT, CHANGELOG,
  docs index; CI status labeled honestly (red until workflow update).

## 2026-12-24

- Fleet built out to **105 agents / 8 departments / 10 teams**
  (Growth, Product Launch, Personal Life, Content & Media, Trading
  Research, Infrastructure, Red, Blue, Tech Outage, Investigation),
  learning-wired with initial training recorded for every agent.
- **Controlled sandbox** added: 105 agents, 970 scenarios
  (925 pass / 0 fail / 45 N/A), per-agent behavior reports,
  defense/reaction matrix.
- **Supervision + training loop** scheduled: daily training cycle,
  weekly full battery + one gap fixed; Supervisor/Chief of Staff health
  reporting across all teams.
- Agent Fleet Live Dashboard launched (step stream, constellation,
  per-agent works/thinks/defends/reacts).
- Repo audit fixes: pytest collection, flake8, index/org reconciliation
  to 105 after parallel pushes.

## Earlier

- Orchestration core: model gateway with policy enforcement, task
  contracts, routing/scheduling, approval gates, screening, telemetry,
  knowledge/memory modules, and legacy agents
  (`analyst/`, `builder/`, `cyber/`, `knowledge/`).
