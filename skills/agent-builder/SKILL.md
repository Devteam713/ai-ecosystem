---
name: agent-builder
description: Build a new agent for Erik's fleet in Devteam713/ai-ecosystem following the established pattern. Use when adding agents or teams, or fixing an agent to pattern.
---

# Agent Builder

All agents go to Devteam713/ai-ecosystem under `agents/<name>/`, categorized by department/team in `agents/AGENTS_INDEX.md` + `agents/ORG_CHART.md`.

## Pattern (every agent)
- Python stdlib only, CLI with JSON output, exit 0/2
- LangChain tools + `SYSTEM_PROMPT.md`
- `AGENT.md` leading with "Its job — what this agent is supposed to do": duties, how it works/thinks, must-never-do, handoffs, data-source status, limits/gate
- `learning.py` + `LEARNING.md` wired to Agent Learning Core; initial training = full test suite as practice, outcome/feedback logged, curriculum scheduled
- Unittests (8+), honest-limits README, MIT LICENSE, zip in `~/workspace/your_files/`
- Synthetic sample data always labeled; missing = unavailable, never invented
- No secrets; secret-shaped input refused, never echoed; PII masked
- Approval gates on sends/posts/buys/submits/bookings; paper-only trading; defensive/authorized-only cyber; no professional-advice claims

## Workflow
1. Gap check first: no duplicates of existing fleet. "Any more I missed" = propose real gaps only.
2. Build, run tests, run sandbox scenarios, record training.
3. Refetch index/org head before push (parallel pushes clobber); extend, never force.
4. Secret scan, push, verify read-back at full SHA. Report tests, commit, fleet count.
5. Real data per agent is Erik's gate — name it, don't fake it.
