# Agents

The fleet is the 105 learning-wired agents listed in
[`AGENTS_INDEX.md`](AGENTS_INDEX.md), organized in
[`ORG_CHART.md`](ORG_CHART.md). Each fleet agent has an `AGENT.md` job file.

Four legacy modules predate the fleet and are **not** counted in the 105:

- `analyst/`, `builder/`, `knowledge/` — early single-module agents.
- `cyber/` — early detection-only, authorization-gated cyber agent
  (empty authorization store by default; see its README). Its
  `exploit_map.py` is CVE-to-framework *knowledge mapping for reporting
  only* — it contains no execution path.

## Departments and teams

8 departments — Executive Office (4), Finance (10), Trading Desk (11),
Revenue (19), Operations (6), Technology (21), Legal/Risk/Security (22),
Knowledge & Development (12) — and 10 teams: Growth, Product Launch,
Personal Life, Content & Media, Trading Research, Infrastructure, Red,
Blue, Tech Outage, Investigation. See [`ORG_CHART.md`](ORG_CHART.md).

## Data labels and boundaries

27 agents are live-connected (read-only), 29 gated on an owner
connection/approval, 49 supplied-data only (2026-12-25 audit; per-agent
status in each `AGENT.md` and in `../sandbox/fleet-live.json`). Demo data
is synthetic and labeled; missing data is `unavailable`, never invented.
Security agents are defensive/authorized-target only, trading agents are
paper-only, and nothing sends/posts/books/submits/moves money without a
human approval gate. See [`../SECURITY.md`](../SECURITY.md).

## Adding an agent

New work goes in the fleet layout: `agents/<name>-agent/` with CLI
(JSON output), tests, `README.md`, `SYSTEM_PROMPT.md`, `AGENT.md`,
`LEARNING.md` + `learning.py`, and `LICENSE`. Update
[`AGENTS_INDEX.md`](AGENTS_INDEX.md) and [`ORG_CHART.md`](ORG_CHART.md)
counts in the same change, then run the sandbox battery
([`../sandbox/README.md`](../sandbox/README.md)). Full rules:
[`../CONTRIBUTING.md`](../CONTRIBUTING.md).
