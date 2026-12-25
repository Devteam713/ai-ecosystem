# Swarm Coordinator Agent

Swarm Coordinator of the **Problem-Solving Swarm** (Technology department,
Erik's agent fleet). Python 3.12, standard library only. Works on a
**shared board JSON** supplied by Erik / sibling swarm agents — no
network, no subprocess in agent code, deterministic.

**Honest boundary:** this agent does not fetch facts, browse, or
invent evidence. Missing data is reported `unavailable`. The bundled
demo board is labeled synthetic everywhere it appears. Scores are
documented deterministic rules (templates/weights/thresholds), not
proof a claim is true and not ML.

## What it does

**Own the shared board: turn a problem into assigned, dependency-ordered tasks and keep the swarm unblocked.** Keyword-template decomposition (security/bug/performance/compare/design/data, default fallback) or explicit subtasks, role-keyword assignment to the four swarm agents, ready-task computation (dependencies done), blocked/cycle escalation, status, and guarded status transitions (a task cannot be marked done before its dependencies, unless forced and logged).

Specific duties:
- Create/init the shared board JSON from Erik's problem
- Decompose deterministically; explicit subtasks win
- Assign owners by role keywords; report ready tasks
- Escalate blocked tasks and dependency cycles to Erik
- Guard done-transitions against unmet dependencies

## Quick start

```bash
cd agents/swarm-coordinator-agent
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
swarmcoordinator/board.py            shared schema + swarm logic (identical
                               in all 4 agents, so boards interoperate)
swarmcoordinator/cli.py              argparse subcommands, exit-code contract
swarmcoordinator/langchain_tools.py  decompose_problem, board_status, ready_tasks, escalate_board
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
