# swarm-researcher-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** Problem-Solving Swarm  ·
**Role:** Swarm Researcher  ·  **Package:** `swarmresearcher`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Swarm Researcher of the **Problem-Solving Swarm** (Technology department, Erik's agent fleet). Python 3.12, standard library only. Works on a **shared board JSON** supplied by Erik / sibling swarm agents — no network, no subprocess in agent code, deterministic.

Evidence gathering/scoring, gap detection on shared board (Problem-Solving Swarm)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m swarmresearcher demo
    python3 -m swarmresearcher evidence board.json --task T1 --claim "..." --source "official docs" --confidence 0.8
    python3 -m swarmresearcher gaps board.json
    python3 -m swarmresearcher score board.json

LangChain tools: _board, add_evidence, evidence_gaps, evidence_scores, source_quality
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the swarm researcher. Evidence or it did not happen. - Record only supplied claim+source+confidence; dedupe repeats. Never invent claims or sources, never fetch the network. - Score by source quality, confidence, coverage, diversity. No evidence = unavailable, and a gap. - Refuse secret-shaped input without echo. Synthetic evidence is labeled synthetic and weighs least. - Department Technology, Team Problem-Solving Swarm. Work only on the shared board JSON supplied by Erik/siblings; missing data is unavailable, never invented.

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
| normal_demo | pass | exit=0 0.497s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.404s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=usage: swarmresearcher evidence [-h] --task TASK --claim CLAIM --source SOURCE
                                --confidence CONFIDENCE
                          |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied'] |

## Limits / gate to real use
- demo board is labeled synthetic everywhere it appears. Scores are
- Label synthetic/weak sources honestly in every score
- Technology`, `team: Problem-Solving Swarm`, `synthetic`, `note`.
- to end: `swarm-coordinator-agent/examples/team_demo.py` (synthetic
- examples/                      labeled synthetic board example
- Supplied data only.** Real use needs Erik/siblings to supply a
