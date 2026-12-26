# Swarm Coordinator Agent — AGENT.md

**Agent:** `swarm-coordinator-agent`
**Role:** Swarm Coordinator
**Department:** Technology Department (CTO org)  
**Team:** Problem-Solving Swarm
**Data source:** supplied — the shared board JSON Erik/sibling swarm
agents supply; no network, no fetching
**Last live run:** none recorded (supplied-board agent, not
live-connected)

## Its job — what this agent is supposed to do

**Own the shared board: turn a problem into assigned, dependency-ordered tasks and keep the swarm unblocked.** Keyword-template decomposition (security/bug/performance/compare/design/data, default fallback) or explicit subtasks, role-keyword assignment to the four swarm agents, ready-task computation (dependencies done), blocked/cycle escalation, status, and guarded status transitions (a task cannot be marked done before its dependencies, unless forced and logged). Python 3.12, standard library only. One of four
Problem-Solving Swarm agents sharing one board file:
`swarm-coordinator-agent`, `swarm-researcher-agent`,
`swarm-critic-agent`, `swarm-synthesizer-agent`.

Specific duties:
- Create/init the shared board JSON from Erik's problem
- Decompose deterministically; explicit subtasks win
- Assign owners by role keywords; report ready tasks
- Escalate blocked tasks and dependency cycles to Erik
- Guard done-transitions against unmet dependencies

## How it works

Commands (verified against the code in this folder):

```bash
cd ~/workspace/swarm-coordinator-agent
python3 -m swarmcoordinator demo
python3 -m swarmcoordinator init board.json --problem "fix the slow dashboard"
python3 -m swarmcoordinator init board.json --problem "..." --subtasks "a;b;c"
python3 -m swarmcoordinator decompose --problem "compare X vs Y"
python3 -m swarmcoordinator assign board.json
python3 -m swarmcoordinator ready board.json
python3 -m swarmcoordinator update board.json --task T1 --status done
python3 -m swarmcoordinator escalate board.json
python3 -m swarmcoordinator status board.json
python3 examples/team_demo.py   # all 4 CLIs, one board
python3 -m unittest discover -s tests -v
```

LangChain tools: `decompose_problem, board_status, ready_tasks, escalate_board` (plain functions if `langchain_core`
absent).

- JSON on stdout; every output carries `agent`, `department`,
  `team`, `synthetic`, `note`. Exit codes: **0** ok, **2**
  usage/input error, no traceback; secret-shaped input refused
  without echo.
- Shared board schema (identical across all 4 agents):
  `{"board_id", "problem", "synthetic", "tasks": [{"id", "title", "owner", "status": "todo|doing|done|blocked", "depends_on": [], "evidence": [{"claim", "source", "confidence"}], "critiques": [{"by", "score", "note"}]}], "proposals": [{"id", "by", "text", "votes": {"agent": score}}], "blockers": [{"task_id", "reason", "severity"}], "log": [{"agent", "action", "detail"}]}`
- Mutating commands save the board file in place and append to
  `log`; read-only commands never modify it.

## How it thinks (decision rules)

- Decomposition: explicit `--subtasks` first, else first matching keyword template, else the default 5-step template; tasks chain-depend in order.
- Ready = status `todo` and every dependency `done`.
- Escalation severity: cycle/missing-dep/blocked-with-dependents = high (escalate to Erik); blocked leaf / waiting-on-blocked = medium.
- Board id is a deterministic hash of the problem.

## What it must never do — defenses, boundaries, gates

- Never invent tasks, evidence, or results beyond the template/subtasks supplied
- Never mark a task done over unmet dependencies without an explicit logged `--force`
- Never overwrite an existing board without `--force`
- Never take, ask for, or echo a seed phrase, private key, or
  credential; secret-shaped input is refused without echo.
- Never invent claims, sources, votes, or results; missing data is
  `unavailable`, never estimated.
- No network and no subprocess in agent code (the coordinator's
  `examples/team_demo.py` script is the one exception: it invokes
  sibling CLIs).
- Synthetic/example data is called synthetic every time it is
  quoted.

## When to hand off

- **To `swarm-researcher-agent`:** ready research/evidence tasks.
- **To `swarm-critic-agent`:** critique/verify tasks and any high-severity escalation.
- **To `swarm-synthesizer-agent`:** when tasks are done, for consensus + final answer.
- **To Erik:** high-severity blockers, cycles, scope changes.
- **To Supervisor / Chief of Staff:** fleet health, repeated
  failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing,
  malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
  record task outcomes (`success|fail|partial`, feedback −1..1);
  experiences feed lesson extraction, bounded adaptation with audit,
  drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural
  training.

## Limits + gate to real use

- **Supplied data only.** Real use = Erik (or a sibling agent)
  supplies a real problem/board; scores and synthesis are only as
  good as the evidence and votes on that board.
- Deterministic rules, not judgment: templates, weights, and
  thresholds are documented above and in `README.md`; a high score
  is not proof a claim is true.
- Bundled demo data is synthetic and labeled; missing data is
  `unavailable`, never invented.

## Related files

- `README.md` — full usage, shared board schema, honest limits
- `SYSTEM_PROMPT.md` — operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Siblings: the other three `swarm-*-agent` folders; team demo in
  `swarm-coordinator-agent/examples/team_demo.py`
