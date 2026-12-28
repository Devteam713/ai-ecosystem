# Cryptography Engineer Agent

**Cryptographic inventory and lifecycle planning: algorithm/key-size weakness flags, key expiry and rotation-due states, owner and purpose completeness, and a rotation queue over supplied inventory metadata.**

Distinct from the Crypto Algorithms Team (hash-merkle, signatures-keys verify-only math, encoding, ZK concepts): this agent manages the operational lifecycle inventory — which systems use which algorithms, when keys expire, what rotates next. It never handles key material, seeds, or signing.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Inventory metadata only: key references, algorithms, sizes, and dates — never private keys, seeds, passwords, or key material of any kind. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies crypto inventory metadata (JSON `{"crypto_assets": [...]}`) — references and dates only, never key material.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/cryptography-engineer-agent
python3 -m cryptography_engineer demo
python3 -m cryptography_engineer analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Weak algorithm flags:** md5, sha1, des, 3des, rc4, ecb mode, RSA under 2048 bits, EC under 224 bits — flagged for migration planning, basis named per asset.
- **Expiry state** vs `--as-of`: expired / rotation due within 30 days / current / no-date-supplied (flagged, never assumed current).
- **Completeness gaps:** missing owner, purpose, algorithm, or key size (where applicable) named per asset.
- **Priority:** expired 100 + weak algorithm 60 + due-soon 40 + criticality weight x 10 + gaps x 5.
- Key references are labels only; any row carrying secret-shaped material is refused whole and never echoed.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Inventory metadata only; it cannot confirm an algorithm is actually in use, correctly implemented, or that rotation happened.
- Weakness flags are standard migration heuristics, not a cryptanalysis or compliance certification.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
