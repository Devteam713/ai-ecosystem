# Encoding + Addresses Agent

Base58Check, bech32 (BIP173), EIP-55 checksums, Bitcoin varints,
and address-type detection over strings **you supply**. Python 3.12,
standard library only (Keccak-256 implemented in pure Python for
EIP-55). Original code, Trading Desk (CIO org), Crypto Algorithms
Team, of Erik's agent fleet.

**No key handling:** WIF, xprv, seed-phrase, and private-key-shaped
input is refused without echo. A valid checksum means the string is
well-formed — it does **not** prove control, funding, or safety to
send to.

## What it does

- **Base58Check** — encode version+payload, decode with checksum
  validation (double-SHA256, 4-byte checksum; 1-byte version split
  labeled).
- **Bech32 (BIP173)** — decode + polymod checksum validation, HRP
  and data values reported. Bech32m/BIP350 uses a different constant
  and reports invalid here — labeled, not silently conflated.
- **EIP-55** — checksum generation/validation via pure-Python
  Keccak-256. All-lower/all-upper addresses carry no checksum:
  validity is `null` (unavailable), never `true`.
- **Varint** — Bitcoin CompactSize encode/decode, non-canonical
  forms rejected.
- **Detect** — Ethereum-style hex / bech32 / Bitcoin base58check
  (P2PKH 0x00, P2SH 0x05) by structure + checksum; unrecognized
  shapes reported as unrecognized, not guessed.

## Quick start

```bash
cd agents/encoding-addresses-agent
python3 -m addrenc demo
python3 -m addrenc eip55 0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed
python3 -m addrenc bech32-decode bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4
python3 -m addrenc base58-encode --version 00 --payload 0000000000000000000000000000000000000000
python3 -m addrenc varint-encode --value 253
python3 -m addrenc detect 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error (no
traceback; secret-shaped input refused without echo).

## Architecture

```
base58.py   Base58Check encode/decode/validate
bech32.py   BIP173 decode + polymod checksum
eip55.py    EIP-55 checksum via keccak.py (pure Python)
varint.py   Bitcoin CompactSize, canonical-form checks
detect.py   address-type detection (structure + checksum)
keccak.py   pure-Python Keccak-f[1600] (not FIPS SHA3)
guard.py    secret-shaped input refusal (no echo), JSON loading
cli.py      argparse subcommands, exit-code contract
langchain_tools.py  6 tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Encoding validity ≠ ownership or safety. Always verify a
  destination address out-of-band in full before any transfer;
  clipboard/address-poisoning attacks exploit look-alikes.
- Detection covers the encodings above; other chains' formats
  report `unrecognized` rather than a guess.
- Demo addresses are public spec vectors, labeled; missing data is
  `unavailable`, never invented.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
