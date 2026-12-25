# ZK Concepts Agent

Zero-knowledge glossary, arithmetic-circuit witness checking,
constraint-count cost estimation, soundness-error arithmetic, and
proof-system setup comparison. Python 3.12, standard library only.
Original code, Trading Desk (CIO org), Crypto Algorithms Team, of
Erik's agent fleet.

**`proof_generated` is always `false`.** This agent explains ZK and
checks circuit witnesses; it never generates, verifies, or simulates
a real proof, and never presents a model estimate as a benchmark.

## What it does

- **Glossary/explainer** — SNARK/STARK, witness, R1CS, trusted
  setup, soundness, nullifiers, recursion, PLONK/Groth16/
  Bulletproofs, and more.
- **Circuit witness checker** — `add`/`mul` gates (`a·b=c` style)
  checked against a supplied witness assignment, over integers or
  modulo a supplied prime. Missing wires are refused (missing =
  unavailable, never assumed). Per-gate satisfaction reported.
- **Cost estimator** — constraint count from gate counts with a
  **labeled model**: stated per-constraint time/RAM assumptions,
  add-gates-fold-free assumption, exclusions listed. Order of
  magnitude, not a benchmark.
- **Soundness error** — Schwartz–Zippel-style bound
  `(degree / 2^field_bits)^repetitions`, reported as bits of
  security with the formula.
- **Setup comparison** — Groth16 vs PLONK vs STARK vs Bulletproofs:
  setup type, proof size, verification, quantum plausibility,
  with implementation-dependence caveat.

## Quick start

```bash
cd agents/zk-concepts-agent
python3 -m zkconcepts demo
python3 -m zkconcepts explain trusted-setup
python3 -m zkconcepts check examples/synthetic_circuit.json
python3 -m zkconcepts cost --mul-gates 100000 --add-gates 50000
python3 -m zkconcepts soundness --field-bits 254 --degree 2
python3 -m zkconcepts setups
python3 -m unittest discover -s tests -v
```

JSON on stdout, every output carries `proof_generated: false`.
Exit codes: **0** ok, **2** usage/input error (no traceback;
secret-shaped input refused without echo).

## Architecture

```
glossary.py   concepts + setup comparison (educational, labeled)
circuit.py    add/mul gate witness checker (integers or mod prime)
cost.py       labeled cost model + soundness arithmetic
guard.py      secret-shaped input refusal (no echo), JSON loading
cli.py        argparse subcommands, exit-code contract
langchain_tools.py  5 tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- No proving/verification library is wrapped; real ZK work needs a
  vetted implementation (circom/snarkjs, arkworks, halo2, …), a
  circuit audit, and ceremony/setup handling — none of which this
  agent substitutes for.
- A real witness is a secret. The demo witness is synthetic; do not
  paste real witnesses into agents or chats.
- Cost/soundness figures are orientation models with assumptions
  attached, not measurements or security proofs.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
