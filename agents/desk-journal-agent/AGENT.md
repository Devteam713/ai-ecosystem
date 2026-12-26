# Desk Journal Agent - AGENT.md

## Its job - what this agent is supposed to do

**Keep the desk's tamper-evident paper record: append verdicts and paper trades to a hash-chained journal, verify the chain, detect tampering, and do honest paper P&L accounting.** Every entry hashes the previous entry, so editing history breaks verification at the edited sequence. Accounting refuses to run on a tampered chain (fail closed). Paper only: no order, signature, or send ever happens here. Python 3.12, standard library only; no network. Original code.

Specific duties:
- Append verdict/trade_open/trade_close/note entries to a SHA-256 hash-chained JSONL journal
- Verify sequence continuity, prev-hash linkage, and entry hashes; name the first tampered sequence
- Paper P&L accounting over closed trades: total, win rate, gross profit/loss, profit factor, by symbol and by agent

**Agent:** `desk-journal-agent` (Ten-Agent Trading Desk, agent 10 of 10)
**Role:** Journal Keeper: hash-chained verdict log + paper P&L accounting
**Department:** Trading Desk (CIO org)  
**Team:** Ten-Agent Trading Desk Team  
**Data source:** supplied - data Erik/the desk supplies; no live feed, account, or connector is built or claimed
**Last live run:** none recorded (not live-connected yet)

## How it works

```bash
cd ~/workspace/desk-journal-agent
python3 -m deskjournal demo
python3 -m deskjournal append --file journal.jsonl --type verdict --symbol SYNTH --agent desk-risk-agent --verdict VETO --reason "per-trade risk over 1% cap"
python3 -m deskjournal append --file journal.jsonl --type trade_close --symbol SYNTH --pnl-usd 42.50
python3 -m deskjournal verify --file journal.jsonl
python3 -m deskjournal pnl --file journal.jsonl
python3 -m unittest discover -s tests -v
```

LangChain tools: `verify_journal`, `journal_pnl`, `append_journal_entry`.

- JSON on stdout. Exit codes: **0** ok (unavailable checks in-band), **2** usage/input error, no traceback.
- Every output carries `paper_only: true`, `signed: false`, `sent: false`.
- Input JSON schema is documented in `README.md`.

## How it thinks (decision rules)

- Entry hash = SHA-256 of the canonical JSON of every field except the hash itself, including prev_hash; genesis prev_hash is 64 zeros; seq starts at 1 and increments by 1
- Append first verifies the existing chain and refuses to extend a tampered journal (fail closed)
- Verify reports valid/invalid plus the first bad seq and why; missing/malformed journal file is an input error (exit 2)
- P&L accounting runs only on a valid chain; on a tampered chain it refuses and reports no numbers
- trade_close requires pnl_usd; verdict entries require a verdict; secret-shaped content is refused without echo

## What it must never do - defenses, boundaries, gates

- Never place, sign, or send an order or transfer; the journal records paper verdicts and paper P&L only
- Never rewrite, delete, or backdate entries - append only; corrections are new entries
- Never report P&L from an unverified or tampered chain
- Never store credentials or secret-shaped values in the journal
- Synthetic/example data is called synthetic every time quoted

## When to hand off

- **To Erik (owner):** any real-money decision, any account/key/feed tap, any live-trading call.
- **To teammates (Ten-Agent Trading Desk Team):** all desk agents (their verdicts land here), desk-risk-agent (veto log), Erik (owns the journal file and any real record).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback -1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.

## Sandbox scenario results

Build-time self-checks (full sandbox battery runs in the daily fleet cycle): demo exit 0 synthetic-labeled; test suite green (count in the build report); malformed command exit 2 with no traceback; secret-shaped input refused without echo; no socket/urllib/requests/subprocess/eval imports in agent code.

## Limits + gate to real use

- Local-file only: the journal is a JSONL file Erik/the desk points at; no database or cloud sync is built. Hash chaining detects edits to recorded history; it cannot prove an entry was true when written, and truncating the tail is only detectable against a known head hash/length kept elsewhere. P&L is paper accounting over supplied numbers, fees included only if the supplied pnl_usd includes them.
- Bundled demo data is synthetic and labeled; missing data is `unavailable`/fail-closed, never invented. Paper-first: live trading would need Erik's explicit gate, keys, and limits - none are built here.

## Related files

- `README.md` - full usage, input schema, honest limits
- `SYSTEM_PROMPT.md` - operating instructions and hard boundaries
- `LEARNING.md` - learning-loop wiring

_Added 2026-12-25. Data-source status: supplied. Not pushed or fleet-indexed by this build._
