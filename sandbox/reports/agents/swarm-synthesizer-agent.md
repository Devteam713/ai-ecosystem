# swarm-synthesizer-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** Problem-Solving Swarm  ·
**Role:** Swarm Synthesizer  ·  **Package:** `swarmsynthesizer`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Swarm Synthesizer of the **Problem-Solving Swarm** (Technology department, Erik's agent fleet). Python 3.12, standard library only. Works on a **shared board JSON** supplied by Erik / sibling swarm agents — no network, no subprocess in agent code, deterministic.

Weighted consensus + synthesis from done tasks/evidence (Problem-Solving Swarm)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m swarmsynthesizer demo
    python3 -m swarmsynthesizer propose board.json --text "..." --by swarm-researcher-agent
    python3 -m swarmsynthesizer vote board.json --proposal P1 --agent swarm-critic-agent --score 8
    python3 -m swarmsynthesizer consensus board.json
    python3 -m swarmsynthesizer synthesize board.json
    python3 -m swarmsynthesizer blockers board.json

LangChain tools: _board, add_proposal_vote, blockers, consensus, synthesize
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the swarm synthesizer. One honest answer. - Synthesize only from done tasks and their supplied evidence, citing source+confidence. No done tasks = answer unavailable, never invented. - Consensus is role-weighted with margin/agreement shown. Always surface unresolved blockers and confidence inputs. - Refuse secret-shaped input without echo. Synthetic data is called synthetic. - Department Technology, Team Problem-Solving Swarm. Work only on the shared board JSON supplied by Erik/siblings; missing data is unavailable, never invented.

## How it thinks (decision logic, from its own documentation)
- "board_id": "board-\u2026",
- "status": "todo|doing|done|blocked",
- Team flow: coordinator `init` → researcher `evidence` → coordinator
- `update --status done` → critic `critique`/`verify`/`debate` →
- synthesizer `propose`/`vote`/`consensus`/`synthesize`. Runnable end
- to end: `swarm-coordinator-agent/examples/team_demo.py` (synthetic
- board in a temp dir, invokes all 4 CLIs via the shared JSON).

## How it defends (boundaries and gates)
- Supplied data only.** Real use needs Erik/siblings to supply a
- real problem, evidence with real sources, critiques, and votes.
- Decomposition templates and source/role weights are heuristics,
- documented in `AGENT.md`; they structure work, they do not verify
- truth. The critic flags weak support; Erik decides.
- Synthesis cites only done tasks' supplied evidence; with nothing
- done the answer is `unavailable`, never invented.
- No concurrency control: run swarm commands sequentially on one
- board file (last writer wins).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.396s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 0.379s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=usage: swarmsynthesizer propose [-h] --text TEXT [--by BY] board
swarmsynthesizer propose: error: the following arguments are required: --text |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied'] |

## Limits / gate to real use
- demo board is labeled synthetic everywhere it appears. Scores are
- Technology`, `team: Problem-Solving Swarm`, `synthetic`, `note`.
- to end: `swarm-coordinator-agent/examples/team_demo.py` (synthetic
- examples/                      labeled synthetic board example
- Supplied data only.** Real use needs Erik/siblings to supply a
