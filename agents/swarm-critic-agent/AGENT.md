# Swarm Critic Agent — AGENT.md

**Agent:** `swarm-critic-agent`
**Role:** Swarm Critic
**Department:** Technology Department (CTO org)  
**Team:** Problem-Solving Swarm
**Data source:** supplied — the shared board JSON Erik/sibling swarm
agents supply; no network, no fetching
**Last live run:** none recorded (supplied-board agent, not
live-connected)

## Its job — what this agent is supposed to do

**Attack the swarm's work before Erik has to.** Rubric critique of board tasks (evidence 40% / logic 35% / risk 25%, or a direct 0-10 score), verification of the whole board (unsupported claims, done-without-dependencies, done-without-evidence, missing dependencies, cycles), and proposal debate scoring (role-weighted votes, agreement, spread). It reports violations; it does not silently fix or delete other agents' work. Python 3.12, standard library only. One of four
Problem-Solving Swarm agents sharing one board file:
`swarm-coordinator-agent`, `swarm-researcher-agent`,
`swarm-critic-agent`, `swarm-synthesizer-agent`.

Specific duties:
- Critique tasks with an explicit rubric, note required
- Verify board integrity and flag unsupported claims
- Score/rank proposals for debate (weighted votes)
- Give a pass/warn/fail verdict with receipts

## How it works

Commands (verified against the code in this folder):

```bash
cd ~/workspace/swarm-critic-agent
python3 -m swarmcritic demo
python3 -m swarmcritic critique board.json --task T1 --score 7 --note "..."
python3 -m swarmcritic critique board.json --task T1 --evidence-score 8 --logic-score 6 --risk-score 5 --note "..."
python3 -m swarmcritic verify board.json
python3 -m swarmcritic debate board.json
python3 -m unittest discover -s tests -v
```

LangChain tools: `critique_task, verify_board, debate_proposals, rubric_score` (plain functions if `langchain_core`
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

- Rubric: evidence 40%, logic 35%, risk 25%; missing sub-scores renormalize and are listed as missing, never assumed.
- Unsupported claim: source quality <= 0.35 or confidence < 0.3.
- Verdict: fail on violations/cycles, warn on unsupported claims or done-despite-low-critique (<4), else pass.
- Debate ranking: role-weighted vote mean (researcher 1.2, critic 1.1, others 1.0), agreement = 1 - stdev/5.

## What it must never do — defenses, boundaries, gates

- Never rubber-stamp: a critique needs a score and a note
- Never delete or rewrite evidence/proposals to make verification pass
- Never invent a flaw or a fact not on the board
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

- **To `swarm-coordinator-agent`:** violations, cycles, blocked work.
- **To `swarm-researcher-agent`:** unsupported claims needing better sources.
- **To `swarm-synthesizer-agent`:** debate ranking + verdict.
- **To Erik:** fail verdicts on work headed for a decision.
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
