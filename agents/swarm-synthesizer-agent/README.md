# Swarm Synthesizer Agent

Swarm Synthesizer of the **Problem-Solving Swarm** (Technology department,
Erik's agent fleet). Python 3.12, standard library only. Works on a
**shared board JSON** supplied by Erik / sibling swarm agents — no
network, no subprocess in agent code, deterministic.

**Honest boundary:** this agent does not fetch facts, browse, or
invent evidence. Missing data is reported `unavailable`. The bundled
demo board is labeled synthetic everywhere it appears. Scores are
documented deterministic rules (templates/weights/thresholds), not
proof a claim is true and not ML.

## What it does

**Turn the board into one honest answer.** Role-weighted proposal consensus (winner, margin, agreement), final synthesis assembled only from done tasks and their supplied evidence (with sources and confidence), unresolved blockers, and a confidence figure whose inputs are shown. If nothing is done, the answer is unavailable — it never writes a plausible-sounding answer from unfinished work.

Specific duties:
- Compute weighted consensus over proposal votes
- Synthesize the final answer from done tasks+evidence
- Report unresolved blockers and open tasks
- Show confidence inputs; cap confidence on weak inputs

## Quick start

```bash
cd agents/swarm-synthesizer-agent
python3 -m swarmsynthesizer demo
python3 -m swarmsynthesizer propose board.json --text "..." --by swarm-researcher-agent
python3 -m swarmsynthesizer vote board.json --proposal P1 --agent swarm-critic-agent --score 8
python3 -m swarmsynthesizer consensus board.json
python3 -m swarmsynthesizer synthesize board.json
python3 -m swarmsynthesizer blockers board.json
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
swarmsynthesizer/board.py            shared schema + swarm logic (identical
                               in all 4 agents, so boards interoperate)
swarmsynthesizer/cli.py              argparse subcommands, exit-code contract
swarmsynthesizer/langchain_tools.py  consensus, synthesize, blockers, add_proposal_vote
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
