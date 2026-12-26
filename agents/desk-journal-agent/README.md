# Desk Journal Agent

**Keep the desk's tamper-evident paper record: append verdicts and paper trades to a hash-chained journal, verify the chain, detect tampering, and do honest paper P&L accounting.** Every entry hashes the previous entry, so editing history breaks verification at the edited sequence. Accounting refuses to run on a tampered chain (fail closed). Paper only: no order, signature, or send ever happens here. Python 3.12, standard library only; no network. Original code.

**Paper-first - hard boundary.** Department: Trading Desk. Team: Ten-Agent Trading Desk (agent 10 of 10). Nothing here places, signs, sends, or posts anything; every output carries `paper_only: true`, `signed: false`, `sent: false`. Nothing is a profit promise. The bundled example is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/desk-journal-agent
python3 -m deskjournal demo
python3 -m deskjournal append --file journal.jsonl --type verdict --symbol SYNTH --agent desk-risk-agent --verdict VETO --reason "per-trade risk over 1% cap"
python3 -m deskjournal append --file journal.jsonl --type trade_close --symbol SYNTH --pnl-usd 42.50
python3 -m deskjournal verify --file journal.jsonl
python3 -m deskjournal pnl --file journal.jsonl
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable checks reported in-band), **2** usage/input error (no traceback; secret-shaped input refused without echo).

## Input schema (supplied data)

```json
{"seq":1,"timestamp":"2026-12-25T20:00:00+00:00","type":"verdict","symbol":"SYNTH","agent":"desk-risk-agent","verdict":"VETO","reason":"...","pnl_usd":null,"data":{},"prev_hash":"000...0","hash":"<sha256>"}  (one JSON object per line, JSONL)
```

Missing required data fails closed (veto / unavailable / refused verdict in-band), never an invented default.

## Decision rules

- Entry hash = SHA-256 of the canonical JSON of every field except the hash itself, including prev_hash; genesis prev_hash is 64 zeros; seq starts at 1 and increments by 1
- Append first verifies the existing chain and refuses to extend a tampered journal (fail closed)
- Verify reports valid/invalid plus the first bad seq and why; missing/malformed journal file is an input error (exit 2)
- P&L accounting runs only on a valid chain; on a tampered chain it refuses and reports no numbers
- trade_close requires pnl_usd; verdict entries require a verdict; secret-shaped content is refused without echo

## Architecture

```
deskjournal/core.py   decision logic (pure stdlib arithmetic)
deskjournal/cli.py    argparse subcommands, exit-code contract
deskjournal/langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Local-file only: the journal is a JSONL file Erik/the desk points at; no database or cloud sync is built. Hash chaining detects edits to recorded history; it cannot prove an entry was true when written, and truncating the tail is only detectable against a known head hash/length kept elsewhere. P&L is paper accounting over supplied numbers, fees included only if the supplied pnl_usd includes them.
- Paper-first: any live feed, account, or order path is a named gate for Erik, not built or claimed here; keys would live in env/secret storage, never in this repo or chat.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: feedback-driven adaptation, **not** ML. See `AGENT.md` for its job, boundaries, and handoffs.
