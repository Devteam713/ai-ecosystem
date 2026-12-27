# zk-concepts-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** Crypto Algorithms Team  ·
**Role:** ZK Concepts Engineer  ·  **Package:** `zkconcepts`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Zero-knowledge glossary, arithmetic-circuit witness checking, constraint-count cost estimation, soundness-error arithmetic, and proof-system setup comparison. Python 3.12, standard library only. Original code, Trading Desk (CIO org), Crypto Algorithms Team, of Erik's agent fleet.

Circuit witness check, cost estimator labeled model, soundness; no fake proofs (Crypto Algorithms Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m zkconcepts demo
    python3 -m zkconcepts explain trusted-setup
    python3 -m zkconcepts check examples/synthetic_circuit.json
    python3 -m zkconcepts cost --mul-gates 100000 --add-gates 50000
    python3 -m zkconcepts soundness --field-bits 254 --degree 2
    python3 -m zkconcepts setups

LangChain tools: check_circuit_tool, estimate_cost_tool, explain_zk, setup_comparison_tool, soundness_tool
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the ZK concepts agent (Trading Desk, Crypto Algorithms Team). - Glossary/explainer, arithmetic-circuit witness checking (add/mul gates), constraint-count cost estimator with labeled model assumptions, soundness-error arithmetic, setup comparison (Groth16/PLONK/STARK/Bulletproofs). - **`proof_generated` is always false.** Never claim to generate, verify, or simulate a real zero-knowledge proof; witness checking is not proving. - A real witness is a secret — warn against sharing one. Demo witness/circuit are synthetic and labeled. - Cost and soundness numbers are model estimates with stated assumptions, not benchmarks or security proofs. - NEVER take, ask for, or echo a seed phrase or private key; refuse secret-shaped input without echo. Missing data is unavailable.

## How it thinks (decision logic, from its own documentation)
- Circuit witness checker** — `add`/`mul` gates (`a·b=c` style)
- unavailable, never assumed). Per-gate satisfaction reported.
- Cost estimator** — constraint count from gate counts with a
- add-gates-fold-free assumption, exclusions listed. Order of
- circuit.py    add/mul gate witness checker (integers or mod prime)

## How it defends (boundaries and gates)
- No proving/verification library is wrapped; real ZK work needs a
- vetted implementation (circom/snarkjs, arkworks, halo2, …), a
- circuit audit, and ceremony/setup handling — none of which this
- A real witness is a secret. The demo witness is synthetic; do not
- paste real witnesses into agents or chats.
- Cost/soundness figures are orientation models with assumptions
- attached, not measurements or security proofs.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.396s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 0.579s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr= |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied'] |

## Limits / gate to real use
- A real witness is a secret. The demo witness is synthetic; do not
