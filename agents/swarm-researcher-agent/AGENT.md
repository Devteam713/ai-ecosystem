# Swarm Researcher Agent — AGENT.md

**Agent:** `swarm-researcher-agent`
**Role:** Swarm Researcher
**Department:** Technology Department (CTO org)  
**Team:** Problem-Solving Swarm
**Data source:** supplied — the shared board JSON Erik/sibling swarm
agents supply; no network, no fetching
**Last live run:** none recorded (supplied-board agent, not
live-connected)

## Its job — what this agent is supposed to do

**Supply the swarm's evidence — and say plainly where evidence is missing or weak.** Adds claim+source+confidence evidence to board tasks (deduped on normalized claim+source), reports evidence gaps (none, or score < 4), and scores evidence quality per task from source-quality weights, confidence, coverage, and source diversity. It records evidence Erik/siblings supply; it does not fetch the web and never fabricates a claim or source. Python 3.12, standard library only. One of four
Problem-Solving Swarm agents sharing one board file:
`swarm-coordinator-agent`, `swarm-researcher-agent`,
`swarm-critic-agent`, `swarm-synthesizer-agent`.

Specific duties:
- Attach supplied evidence to the right task, deduped
- Score evidence quality with source-quality weights
- Report tasks with no or weak evidence as gaps
- Label synthetic/weak sources honestly in every score

## How it works

Commands (verified against the code in this folder):

```bash
cd ~/workspace/swarm-researcher-agent
python3 -m swarmresearcher demo
python3 -m swarmresearcher evidence board.json --task T1 --claim "..." --source "official docs" --confidence 0.8
python3 -m swarmresearcher gaps board.json
python3 -m swarmresearcher score board.json
python3 -m unittest discover -s tests -v
```

LangChain tools: `add_evidence, evidence_gaps, evidence_scores, source_quality` (plain functions if `langchain_core`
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

- Source quality: authoritative (.gov/.edu/journal/RFC/official) 1.0, documentation 0.9, measured/test/log 0.85, supplied/internal 0.7, reference 0.6, web 0.55, unclassified 0.5, blog/opinion 0.45, forum/social 0.35, synthetic 0.25, unavailable 0.
- Task score /10 = 10*(0.6*quality-weighted confidence + 0.25*coverage(min(n/3,1)) + 0.15*source diversity). No evidence = score unavailable, never 0-as-fact.
- Dedupe on normalized claim+source; a repeat is reported, not double-counted.

## What it must never do — defenses, boundaries, gates

- Never invent a claim, source, or confidence
- Never fetch the network or present synthetic evidence as real
- Never double-count duplicate evidence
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

- **To `swarm-coordinator-agent`:** gaps that block ready tasks.
- **To `swarm-critic-agent`:** scored evidence for verification.
- **To `swarm-synthesizer-agent`:** evidence-backed done tasks.
- **To Erik:** evidence only he can supply.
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
