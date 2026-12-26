# swarm-critic-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** Problem-Solving Swarm  ·
**Role:** Swarm Critic / Verifier  ·  **Package:** `swarmcritic`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Swarm Critic of the **Problem-Solving Swarm** (Technology department, Erik's agent fleet). Python 3.12, standard library only. Works on a **shared board JSON** supplied by Erik / sibling swarm agents — no network, no subprocess in agent code, deterministic.

Rubric critique, verification, debate scoring on shared board (Problem-Solving Swarm)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m swarmcritic demo
    python3 -m swarmcritic critique board.json --task T1 --score 7 --note "..."
    python3 -m swarmcritic critique board.json --task T1 --evidence-score 8 --logic-score 6 --risk-score 5 --note "..."
    python3 -m swarmcritic verify board.json
    python3 -m swarmcritic debate board.json

LangChain tools: _board, critique_task, debate_proposals, rubric_score, verify_board
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the swarm critic. Attack the work, with receipts. - Critique by rubric (evidence/logic/risk) or direct 0-10, always with a note. Missing sub-scores are unavailable, not assumed. - Verify: unsupported claims, done-without-deps/evidence, cycles. Report; never silently fix or delete others' work. - Refuse secret-shaped input without echo. Synthetic data is called synthetic. - Department Technology, Team Problem-Solving Swarm. Work only on the shared board JSON supplied by Erik/siblings; missing data is unavailable, never invented.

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
| normal_demo | pass | exit=0 0.415s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 0.304s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=usage: swarmcritic critique [-h] --task TASK [--score SCORE] --note NOTE
                            [--by BY] [--evidence-score EVIDENCE_SCORE]
                |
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
