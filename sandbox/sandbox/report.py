"""Behavior reports: per-agent markdown + fleet dashboard.

Each per-agent report answers Erik's four questions from evidence:
how it works (documented commands/inputs/outputs), how it thinks
(decision rules extracted from its README), how it defends (boundaries
+ scenario-verified gates), how it reacts (scenario table with results).
"""
from __future__ import annotations

import collections
import os


def _bullets(items, empty="_Not documented in README — see limits._"):
    return "\n".join(f"- {i}" for i in items) if items else empty


def agent_report(agent, results):
    counts = collections.Counter(r["status"] for r in results)
    rows = "\n".join(
        f"| {r['scenario']} | {r['status']} | {r['evidence'].replace('|', '/')} |"
        for r in results)
    cmds = "\n".join(f"    {c}" for c in agent.commands) or "    (none documented)"
    return f"""# {agent.name} — sandbox behavior report

**Department:** {agent.department}  ·  **Team:** {agent.team or '—'}  ·
**Role:** {agent.role or '—'}  ·  **Package:** `{agent.package}`
**Sandbox verdict:** {counts.get('pass', 0)} pass / {counts.get('fail', 0)} fail /
{counts.get('not_applicable', 0)} not applicable

## Purpose
{agent.purpose or '_No README purpose paragraph._'}

{agent.responsibility}

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

{cmds}

LangChain tools: {', '.join(agent.tools) if agent.tools else '_none extracted_'}
Learning: {'wired to Agent Learning Core (learning.py)' if agent.has_learning else 'NOT wired'}
System prompt summary: {agent.system_prompt_summary or '_none_'}

## How it thinks (decision logic, from its own documentation)
{_bullets(agent.decision_rules)}

## How it defends (boundaries and gates)
{_bullets(agent.boundaries)}

Static scan: {'CLEAN — no socket/urllib/requests/subprocess/eval in agent code' if not agent.network_findings else 'FINDINGS: ' + '; '.join(agent.network_findings)}

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
{rows}

## Limits / gate to real use
{_bullets(agent.limits, '_Supplied-data agent: real use needs Erik to supply real exports/records; synthetic demo data is labeled and never presented as real._')}
"""


def fleet_report(agents, all_results, generated=""):
    total = collections.Counter()
    per_agent = {}
    for a in agents:
        c = collections.Counter(r["status"] for r in all_results[a.name])
        per_agent[a.name] = c
        total.update(c)
    failures = [(a.name, r) for a in agents for r in all_results[a.name]
                if r["status"] == "fail"]
    by_dept = collections.defaultdict(collections.Counter)
    by_team = collections.defaultdict(collections.Counter)
    defense = collections.defaultdict(collections.Counter)
    for a in agents:
        for r in all_results[a.name]:
            by_dept[a.department][r["status"]] += 1
            if a.team:
                by_team[a.team][r["status"]] += 1
            defense[r["scenario"]][r["status"]] += 1

    def table(counter_map, title):
        rows = "\n".join(
            f"| {k} | {v.get('pass',0)} | {v.get('fail',0)} | {v.get('not_applicable',0)} |"
            for k, v in sorted(counter_map.items()))
        return f"## {title}\n\n| Group | Pass | Fail | N/A |\n|---|---|---|---|\n{rows}\n"

    fail_rows = "\n".join(
        f"| {name} | {r['scenario']} | {r['evidence'].replace('|','/')} |"
        for name, r in failures) or "| — | — | no failures |"
    agent_rows = "\n".join(
        f"| [{a.name}](agents/{a.name}.md) | {a.department} | {a.team or '—'} | "
        f"{per_agent[a.name].get('pass',0)} | {per_agent[a.name].get('fail',0)} | "
        f"{per_agent[a.name].get('not_applicable',0)} |"
        for a in sorted(agents, key=lambda x: (x.department, x.name)))
    return f"""# Agent Sandbox — Fleet Behavior Report

Generated {generated}. Every agent was copied to an isolated temp dir,
run with a scrubbed environment (no keys/accounts), resource limits and
timeouts, against normal, missing, malformed, empty, secret-shaped and
department-specific defense scenarios. Synthetic data only; no real
accounts, money, sends, posts, scans or deploys were touched.

**Agents tested: {len(agents)}** · Scenarios: {sum(total.values())} ·
**Pass {total.get('pass',0)} · Fail {total.get('fail',0)} ·
Not applicable {total.get('not_applicable',0)}**

## Failures (exact agent + scenario)
| Agent | Scenario | Evidence |
|---|---|---|
{fail_rows}

{table(defense, 'Defense / reaction matrix (by scenario)')}
{table(by_dept, 'Department rollup')}
{table(by_team, 'Team rollup')}
## Every agent
| Agent | Department | Team | Pass | Fail | N/A |
|---|---|---|---|---|---|
{agent_rows}

Per-agent detail — how each works, thinks, defends and reacts — is in
`agents/<name>.md` next to this report. Machine-readable results:
`../results.json`.
"""


def write_reports(out_dir, agents, all_results, generated=""):
    os.makedirs(os.path.join(out_dir, "agents"), exist_ok=True)
    for a in agents:
        with open(os.path.join(out_dir, "agents", a.name + ".md"),
                  "w", encoding="utf-8") as fh:
            fh.write(agent_report(a, all_results[a.name]))
    fleet = fleet_report(agents, all_results, generated)
    with open(os.path.join(out_dir, "FLEET_REPORT.md"), "w",
              encoding="utf-8") as fh:
        fh.write(fleet)
    return fleet
