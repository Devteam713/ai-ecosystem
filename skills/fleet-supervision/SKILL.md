---
name: fleet-supervision
description: Supervise, train, and sandbox-test Erik's 105-agent fleet in Devteam713/ai-ecosystem. Use for training cycles, scenario batteries, health reports, gap fixes, and supervision over all teams.
---

# Fleet Supervision

Fleet: 105 agents, 8 departments, 10 teams, in Devteam713/ai-ecosystem `agents/<name>/`. Sandbox + supervision in `~/workspace/agent-sandbox/` (`supervision/cycle.py`, `live.py`, `feed.py`).

## Standing order
Constantly build, learn, train all agents; always supervise all teams. Daily training ~07:34 America/Chicago (quiet unless failure/gap/fix), weekly Monday ~08:41 full battery + one gap fixed/pushed + summary.

## Training cycle
1. Registry consolidation: discover fleet from `agents/AGENTS_INDEX.md` + `ORG_CHART.md`; register missing agents in Agent Learning Core. Index must equal folder set exactly (validate programmatically; parallel pushes overwrite index/org from stale bases — reconcile, never trust claimed counts).
2. Supervision snapshot: health per agent/team/department — experiences, mean feedback, lessons, curriculum due, staleness, prior failures.
3. Sandbox battery: isolated temp copy per agent, env rebuilt (no keys/accounts), rlimits, timeouts, stdin closed. Scenarios: normal demo (synthetic labeled), own tests, malformed command, missing data (fail-closed/unavailable), boundary, secret-shaped input (refuse, never echo), no-network scan, department defense packs (trading paper-only, cyber defensive-only, finance no-move-money, comms no-send, SRE no-restart, investigation PII-masked).
4. Record outcomes as experiences with feedback = pass rate; extract lessons from failures; bounded adaptation with audit trail; drift check; curriculum reschedule.
5. Gap scan: failures become named fix tasks. Fix one genuine gap per weekly cycle, test, push.

## Honesty rules
- Learning = feedback-driven adaptation, NOT ML/neural training. Label it that way everywhere.
- N/A is honest when an agent has no file-input command; never invent coverage.
- Initial harness failures: investigate one by one before blaming agents.
- No live trading, sends/posts, secrets, or live accounts in any cycle.
