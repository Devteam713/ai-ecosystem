# Signatures + Keys Agent

**Verify-only** secp256k1 ECDSA verification, public-key
fingerprints, and a key/signature concepts explainer, over values
**you supply**. Python 3.12, standard library only. Original code,
Trading Desk (CIO org), Crypto Algorithms Team, of Erik's agent fleet.

**Hard boundary:** this agent never generates, accepts, stores, or
echoes a private key or seed phrase, and contains **no signing
operation**. Secret-shaped input — including a bare 32-byte value
where a public key belongs — is refused without echo. Signing, if
ever needed, happens in Erik's own wallet, never here.

## What it does

- **ECDSA verify (secp256k1, pure Python)** — supplied public key
  (33-byte compressed or 65-byte uncompressed hex, point validated
  on-curve), 32-byte message hash, and signature scalars `r`, `s`
  (range-checked). Reports `valid` plus the **s-malleability flag**:
  `(r, n−s)` also verifies, so high-s (`s > n/2`) is flagged even
  when valid (BIP146 low-s rule).
- **Public-key fingerprint** — compressed/uncompressed encodings and
  SHA-256 fingerprint of the compressed form.
- **Concepts explainer** — private/public keys, seed phrases, ECDSA,
  s-malleability, Schnorr/BIP340, Ed25519, nonce reuse, message
  hashing — each with what this agent does/does not do about it.

## Quick start

```bash
cd agents/signatures-keys-agent
python3 -m sigkeys demo
python3 -m sigkeys verify --file examples/synthetic_signature.json
python3 -m sigkeys fingerprint --public-key 0279be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798
python3 -m sigkeys explain s-malleability
python3 -m unittest discover -s tests -v
```

JSON on stdout, every output carries `verify_only: true, signed:
false`. Exit codes: **0** ok, **2** usage/input error (no traceback;
secret-shaped input refused without echo).

## Architecture

```
secp256k1.py  curve arithmetic, pubkey parsing, ECDSA verify, fingerprint
concepts.py   glossary/explainer (educational, labeled)
guard.py      secret-shaped input refusal (no echo), JSON loading
cli.py        argparse subcommands, exit-code contract
langchain_tools.py  3 tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Verification is over supplied values: a valid result proves the
  holder of the matching private key signed that exact hash. It does
  not identify a person, and the hashing/domain-separation policy
  belongs to the caller's protocol.
- Pure-Python curve math is not constant-time; that is acceptable
  for verification of public values and one more reason signing must
  never happen here.
- The demo signature is a synthetic textbook vector (generator point
  as public key, high-s on purpose), labeled synthetic.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
