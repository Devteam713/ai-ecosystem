# Swarm Synthesizer Agent — AGENT.md

**Agent:** `swarm-synthesizer-agent`
**Role:** Swarm Synthesizer
**Department:** Technology Department (CTO org)  
**Team:** Problem-Solving Swarm
**Data source:** supplied — the shared board JSON Erik/sibling swarm
agents supply; no network, no fetching
**Last live run:** none recorded (supplied-board agent, not
live-connected)

## Its job — what this agent is supposed to do

**Turn the board into one honest answer.** Role-weighted proposal consensus (winner, margin, agreement), final synthesis assembled only from done tasks and their supplied evidence (with sources and confidence), unresolved blockers, and a confidence figure whose inputs are shown. If nothing is done, the answer is unavailable — it never writes a plausible-sounding answer from unfinished work. Python 3.12, standard library only. One of four
Problem-Solving Swarm agents sharing one board file:
`swarm-coordinator-agent`, `swarm-researcher-agent`,
`swarm-critic-agent`, `swarm-synthesizer-agent`.

Specific duties:
- Compute weighted consensus over proposal votes
- Synthesize the final answer from done tasks+evidence
- Report unresolved blockers and open tasks
- Show confidence inputs; cap confidence on weak inputs

## How it works

Commands (verified against the code in this folder):

```bash
cd ~/workspace/swarm-synthesizer-agent
python3 -m swarmsynthesizer demo
python3 -m swarmsynthesizer propose board.json --text "..." --by swarm-researcher-agent
python3 -m swarmsynthesizer vote board.json --proposal P1 --agent swarm-critic-agent --score 8
python3 -m swarmsynthesizer consensus board.json
python3 -m swarmsynthesizer synthesize board.json
python3 -m swarmsynthesizer blockers board.json
python3 -m unittest discover -s tests -v
```

LangChain tools: `consensus, synthesize, blockers, add_proposal_vote` (plain functions if `langchain_core`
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

- Consensus rule: weighted score >= 6, agreement >= 0.6, margin over next >= 0.5 (weights: researcher 1.2, critic 1.1, coordinator/synthesizer 1.0).
- Confidence = 0.4*done_ratio + 0.4*evidence_norm + 0.2*critique_norm - blocker penalty (0.05 each, cap 0.2), clamped [0,1]; missing critique counts 0 and is labeled unavailable.
- Final answer lines cite claim, source, confidence per done task; no done tasks = answer unavailable.

## What it must never do — defenses, boundaries, gates

- Never synthesize an answer from todo/blocked tasks
- Never hide blockers or low confidence behind prose
- Never invent claims, votes, or consensus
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

- **To Erik:** final answer + confidence + blockers (the decision is his).
- **To `swarm-coordinator-agent`:** open tasks/blockers to re-plan.
- **To `swarm-researcher-agent` / `swarm-critic-agent`:** weak-evidence or low-critique inputs capping confidence.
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
