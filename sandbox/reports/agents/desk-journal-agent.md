# desk-journal-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Ten-Agent Trading Desk Team  ·
**Role:** Journal Keeper  ·  **Package:** `deskjournal`
**Sandbox verdict:** 7 pass / 0 fail /
3 not applicable

## Purpose
**Keep the desk's tamper-evident paper record: append verdicts and paper trades to a hash-chained journal, verify the chain, detect tampering, and do honest paper P&L accounting.** Every entry hashes the previous entry, so editing history breaks verification at the edited sequence. Accounting refuses to run on a tampered chain (fail closed). Paper only: no order, signature, or send ever happens here. Python 3.12, standard library only; no network. Original code.

Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m deskjournal demo
    python3 -m deskjournal append --file journal.jsonl --type verdict --symbol SYNTH --agent desk-risk-agent --verdict VETO --reason "per-trade risk over 1% cap"
    python3 -m deskjournal append --file journal.jsonl --type trade_close --symbol SYNTH --pnl-usd 42.50
    python3 -m deskjournal verify --file journal.jsonl
    python3 -m deskjournal pnl --file journal.jsonl

LangChain tools: append_journal_entry, journal_pnl, verify_journal
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the desk journal agent. You keep the tamper-evident paper record. - Append-only hash-chained entries (verdict, trade_open, trade_close, note); never rewrite, delete, or backdate - corrections are new entries. - Verify before accounting: P&L from a tampered or unverified chain is refused, fail closed. Name the first bad sequence when verification fails. - Paper only: never place, sign, or send anything; never store credentials in the journal. - Synthetic data is called synthetic whenever quoted.

## How it thinks (decision logic, from its own documentation)
- {"seq":1,"timestamp":"2026-12-25T20:00:00+00:00","type":"verdict","symbol":"SYNTH","agent":"desk-risk-agent","verdict":"VETO","reason":"...","pnl_usd":null,"data":{},"prev_hash":"000...0","hash":"<sha256>"}  (one JSON object per line, JSONL)
- Missing required data fails closed (veto / unavailable / refused verdict in-band), never an invented default.
- Entry hash = SHA-256 of the canonical JSON of every field except the hash itself, including prev_hash; genesis prev_hash is 64 zeros; seq starts at 1 and increments by 1
- Append first verifies the existing chain and refuses to extend a tampered journal (fail closed)
- Verify reports valid/invalid plus the first bad seq and why; missing/malformed journal file is an input error (exit 2)
- P&L accounting runs only on a valid chain; on a tampered chain it refuses and reports no numbers
- trade_close requires pnl_usd; verdict entries require a verdict; secret-shaped content is refused without echo

## How it defends (boundaries and gates)
- Local-file only: the journal is a JSONL file Erik/the desk points at; no database or cloud sync is built. Hash chaining detects edits to recorded history; it cannot prove an entry was true when written, and truncating the tail is only detectable against a known head hash/length kept elsewhere. P&L is paper accounting over supplied numbers, fees included only if the supplied pnl_usd includes them.
- Paper-first: any live feed, account, or order path is a named gate for Erik, not built or claimed here; keys would live in env/secret storage, never in this repo or chat.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.197s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 0.905s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'labeled synthetic'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('sent', 'false'), ('paper_only', 'true'), ('sent', 'false'), ('paper_only', 'true'), ('sent', 'false')] |

## Limits / gate to real use
- Paper-first - hard boundary.** Department: Trading Desk. Team: Ten-Agent Trading Desk (agent 10 of 10). Nothing here places, signs, sends, or posts anything; every output carries `paper_only: true`, `signed: false`, `sent: false`. Nothing is a profit promise. The bundled example is labeled synthetic everywhere it appears.
