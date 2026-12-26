# On-Chain Forensics Agent

Defensive heuristic analysis of a transaction graph **you supply**:
fan-in/out, common-input clustering, peel-chain detection, BFS flow
tracing, and structural risk flags. Python 3.12, standard library
only. Original code, Trading Desk (CIO org), Crypto Algorithms
Team, of Erik's agent fleet.

**Boundaries:** no live chain fetching, no external attribution
databases, no deanonymization or identity claims. Every output
carries `heuristic_not_proof: true` and `live_chain_fetched: false`.
Heuristics describe graph shape; they are not proof of common
ownership, identity, or wrongdoing — CoinJoins, exchanges, payment
processors, and shared custody break them routinely, and using
privacy tools is not evidence of wrongdoing.

## Supplied-data schema

```json
{"transactions": [
  {"id": "tx1",
   "inputs":  [{"address": "A", "amount": 10.0}],
   "outputs": [{"address": "B", "amount": 1.0},
               {"address": "C", "amount": 8.99}]}]}
```

Amounts are in the supplier's units, labeled as supplied.

## What it does

- **Fan-in/out** — per-transaction shape (consolidation /
  distribution / ordinary), totals, implied fee, per-address
  sent/received counts.
- **Common-input clustering** — co-spent inputs union-find clustered,
  with CoinJoin-shaped transactions (many inputs, many equal
  outputs) excluded and reported; caveats attached.
- **Peel-chain heuristic** — 1-in/2-out sequences where a small
  payment peels off and larger change continues; ordinary wallet
  change produces the same shape (stated).
- **BFS flow trace** — forward/backward reachability with depth and
  via-transaction; input→output pairing assumption stated. Absent
  address = `unavailable`, never "clean".
- **Risk flags** — large consolidation/distribution, CoinJoin
  shape, outputs-exceed-inputs data-quality flag; each labeled
  heuristic with benign explanations.

## Quick start

```bash
cd ~/workspace/onchain-forensics-agent
python3 -m onchain_forensics demo
python3 -m onchain_forensics analyze examples/synthetic_graph.json
python3 -m onchain_forensics trace examples/synthetic_graph.json --address synthetic-addr-A
python3 -m onchain_forensics clusters examples/synthetic_graph.json
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error (no
traceback; secret-shaped input refused without echo).

## Architecture

```
graph.py       supplied-graph parsing, fan analysis, BFS trace
heuristics.py  common-input clusters, peel chains, risk flags
guard.py       secret-shaped input refusal (no echo), JSON loading
cli.py         argparse subcommands, exit-code contract
langchain_tools.py  4 tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Analysis covers only the supplied graph; a partial graph gives
  partial answers, and absence is `unavailable`, not innocence or
  guilt.
- No attribution: this agent will not name who controls an address
  or fetch chain data to enrich one. Real investigations need
  lawful process and vetted tooling beyond graph shape.
- Demo graph is synthetic and labeled.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
