# Hash + Merkle Agent

SHA-256, double-SHA256, SHA3-256, pure-Python **Keccak-256**, and
Merkle root/proof/verify over input **you supply**. Python 3.12,
standard library only. Original code, Trading Desk (CIO org),
Crypto Algorithms Team, of Erik's agent fleet.

**sha3-256 ≠ keccak256.** `hashlib.sha3_256` is FIPS 202 SHA3-256
(suffix `0x06`); Ethereum uses original Keccak-256 (suffix `0x01`).
They give different digests. This agent implements Keccak-f[1600]
directly (test vector: empty input →
`c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470`)
and labels which hash every output used.

## What it does

- **Hashes** — `sha256`, `double-sha256` (Bitcoin hash256), `sha3-256`
  (FIPS), `keccak256` (pure Python), over `--text` (UTF-8) or `--hex`.
- **Merkle trees** — root, inclusion proof, and verification.
  Convention, labeled in every output: leaves are SHA-256 of the leaf
  strings (or supplied 32-byte leaf hashes verbatim); an **odd node is
  duplicated** to form its pair (Bitcoin-style); parent =
  `sha256(left || right)`. Systems that promote the odd node instead
  produce different roots — the convention is part of the answer.

## Quick start

```bash
cd agents/hash-merkle-agent
python3 -m hashmerkle demo
python3 -m hashmerkle hash --algorithm keccak256 --text ""
python3 -m hashmerkle hash-all --text hello
python3 -m hashmerkle root --leaves alpha beta gamma
python3 -m hashmerkle proof --file examples/synthetic_leaves.json --index 2
python3 -m hashmerkle verify proof.json   # {"leaf","proof","root_hex"}
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error (no
traceback; secret-shaped input refused without echo).

## Architecture

```
hashes.py   sha256 / double-sha256 / sha3-256 / keccak256 dispatch
keccak.py   pure-Python Keccak-f[1600], Keccak-256 (not FIPS SHA3)
merkle.py   root / proof / verify, odd-node-duplicate convention
guard.py    secret-shaped input refusal (no echo), JSON loading
cli.py      argparse subcommands, exit-code contract
langchain_tools.py  5 tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Hashing proves nothing about who produced the input; a Merkle proof
  proves inclusion under the stated convention, not that the leaf
  data is true.
- Pure-Python Keccak is for correctness/education, not throughput;
  large inputs will be slow. No network, no keys, nothing signed.
- The demo leaves are synthetic and labeled; missing data is
  `unavailable`, never invented.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
