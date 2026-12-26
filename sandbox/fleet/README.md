# Canonical fleet roster (local discovery source of truth)

`AGENTS_INDEX.md` + `ORG_CHART.md` here are the synced copies of
`Devteam713/ai-ecosystem` `agents/AGENTS_INDEX.md` / `agents/ORG_CHART.md`
(132 agents, 13 teams as of 2026-12-26). Sandbox discovery, supervision
cycle, and feed generation read ONLY these files — never a stale
`ai-ecosystem-*-stage/` directory. When agents are added/removed, update
the repo index/org AND copy both files here in the same change, then
re-run the sandbox battery + supervision cycle + feed. The feed and
results writers refuse to shrink the fleet (regression guard) unless
`--allow-shrink` is passed explicitly.
