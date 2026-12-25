# Skills

Reusable playbooks for working with this fleet. Each skill is a `SKILL.md` with YAML frontmatter (`name`, `description`) followed by workflow, rules, and verification steps. Load the skill whose description matches the task before starting.

## Fleet operations
- [fleet-supervision](fleet-supervision/SKILL.md) — training cycles, sandbox battery, supervision over all teams
- [agent-builder](agent-builder/SKILL.md) — build a new agent to the fleet pattern
- [live-connectors](live-connectors/SKILL.md) — fail-closed live-data adapters, live/gated/supplied labels
- [dashboard-feed](dashboard-feed/SKILL.md) — public `fleet-live.json` feed + live dashboard
- [project-memory](project-memory/SKILL.md) — one datapack for every coding tool, drift sync, lifecycle gates

## Repo & security
- [github-push](github-push/SKILL.md) — push without the workflow-403 / stale-read traps
- [public-repo-audit](public-repo-audit/SKILL.md) — secrets, personal data, honest claims before/after going public
- [security-review](security-review/SKILL.md) — auth, secrets, injection, SSRF, prompt-injection checks
- [sentenial-x-security-ops](sentenial-x-security-ops/SKILL.md) — authorized-target security operations
- [sre-incident-investigation](sre-incident-investigation/SKILL.md) — incident impact, timeline, safe mitigation

## General agent work
- [agent-memory](agent-memory/SKILL.md) — durable memory: store, recall, update, forget
- [code-execution](code-execution/SKILL.md) — write, run, verify code safely
- [data-analysis](data-analysis/SKILL.md) — reconciled, labeled numbers
- [rag-retrieval](rag-retrieval/SKILL.md) — grounded answers from a corpus
- [task-planning](task-planning/SKILL.md) — executable plans with checkpoints
- [tool-use](tool-use/SKILL.md) — reliable tool design and calling
- [web-research](web-research/SKILL.md) — sourced, verified live-web research

Boundaries that apply to every skill: defensive/authorized-only security work, paper-only trading, approval gates on sends/posts/submits, no secrets in chat/files, missing data labeled unavailable — never invented.
