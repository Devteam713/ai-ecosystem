# Swarm Critic Agent

Swarm Critic of the **Problem-Solving Swarm** (Technology department,
Erik's agent fleet). Python 3.12, standard library only. Works on a
**shared board JSON** supplied by Erik / sibling swarm agents — no
network, no subprocess in agent code, deterministic.

**Honest boundary:** this agent does not fetch facts, browse, or
invent evidence. Missing data is reported `unavailable`. The bundled
demo board is labeled synthetic everywhere it appears. Scores are
documented deterministic rules (templates/weights/thresholds), not
proof a claim is true and not ML.

## What it does

**Attack the swarm's work before Erik has to.** Rubric critique of board tasks (evidence 40% / logic 35% / risk 25%, or a direct 0-10 score), verification of the whole board (unsupported claims, done-without-dependencies, done-without-evidence, missing dependencies, cycles), and proposal debate scoring (role-weighted votes, agreement, spread). It reports violations; it does not silently fix or delete other agents' work.

Specific duties:
- Critique tasks with an explicit rubric, note required
- Verify board integrity and flag unsupported claims
- Score/rank proposals for debate (weighted votes)
- Give a pass/warn/fail verdict with receipts

## Quick start

```bash
cd agents/swarm-critic-agent
python3 -m swarmcritic demo
python3 -m swarmcritic critique board.json --task T1 --score 7 --note "..."
python3 -m swarmcritic critique board.json --task T1 --evidence-score 8 --logic-score 6 --risk-score 5 --note "..."
python3 -m swarmcritic verify board.json
python3 -m swarmcritic debate board.json
python3 -m unittest discover -s tests -v
```

JSON on stdout, every output carries `agent`, `department:
Technology`, `team: Problem-Solving Swarm`, `synthetic`, `note`.
Exit codes: **0** ok, **2** usage/input error (no traceback;
secret-shaped input refused without echo).

## Shared board schema (all 4 swarm agents)

```json
{
  "board_id": "board-\u2026",
  "problem": "\u2026",
  "synthetic": false,
  "tasks": [
    {
      "id": "T1",
      "title": "\u2026",
      "owner": "\u2026",
      "status": "todo|doing|done|blocked",
      "depends_on": [],
      "evidence": [
        {
          "claim": "\u2026",
          "source": "\u2026",
          "confidence": 0.8
        }
      ],
      "critiques": [
        {
          "by": "\u2026",
          "score": 7,
          "note": "\u2026"
        }
      ]
    }
  ],
  "proposals": [
    {
      "id": "P1",
      "by": "\u2026",
      "text": "\u2026",
      "votes": {
        "agent": 8
      }
    }
  ],
  "blockers": [
    {
      "task_id": "T1",
      "reason": "\u2026",
      "severity": "high|medium"
    }
  ],
  "log": [
    {
      "agent": "\u2026",
      "action": "\u2026",
      "detail": "\u2026"
    }
  ]
}
```

Team flow: coordinator `init` → researcher `evidence` → coordinator
`update --status done` → critic `critique`/`verify`/`debate` →
synthesizer `propose`/`vote`/`consensus`/`synthesize`. Runnable end
to end: `swarm-coordinator-agent/examples/team_demo.py` (synthetic
board in a temp dir, invokes all 4 CLIs via the shared JSON).

## Architecture

```
swarmcritic/board.py            shared schema + swarm logic (identical
                               in all 4 agents, so boards interoperate)
swarmcritic/cli.py              argparse subcommands, exit-code contract
swarmcritic/langchain_tools.py  critique_task, verify_board, debate_proposals, rubric_score
learning.py                    Agent Learning Core hook (LEARNING.md)
examples/                      labeled synthetic board example
tests/                         unittest suite
```

## Honest limits / gate to real use

- **Supplied data only.** Real use needs Erik/siblings to supply a
  real problem, evidence with real sources, critiques, and votes.
- Decomposition templates and source/role weights are heuristics,
  documented in `AGENT.md`; they structure work, they do not verify
  truth. The critic flags weak support; Erik decides.
- Synthesis cites only done tasks' supplied evidence; with nothing
  done the answer is `unavailable`, never invented.
- No concurrency control: run swarm commands sequentially on one
  board file (last writer wins).

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
