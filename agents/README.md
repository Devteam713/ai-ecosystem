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

New work goes in the fleet layout: `agents/<name>-agent/` with CLI,
tests, `SYSTEM_PROMPT.md`, `AGENT.md`, and learning wiring.
