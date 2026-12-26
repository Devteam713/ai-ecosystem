# Desk Chief Agent

Final-decision aggregator for Erik's Ten-Agent Trading Desk: 9 seat verdicts in, one paper decision out, Risk veto absolute.
Python 3.12, standard library only; no database, no connectors, no
network, no wallet. Original code, Trading Desk, Ten-Agent Trading
Desk, of Erik's agent fleet.

**Paper-first — hard boundary.** This agent never places a real order,
never signs or sends a transaction, and never holds keys. Every output
carries `paper_only: true`, `signed: false`, `sent: false`. It does
arithmetic/checks over data you supply and returns a desk verdict or
quote. Nothing here is a profit promise. The bundled example is labeled
synthetic everywhere it appears.

## What it does

- **Aggregation** — tally, quorum, confidence-weighted score over the 9 seats.
- **Risk veto absolute** — overrides quorum, score, and every approval; any veto blocks approval.
- **Fail-closed** — missing/abstaining Risk, missed quorum, or unscored board = NO_DECISION.
- **Paper fill authorization only** — capped at 1% of paper bankroll; nothing executed, signed, or sent.

## Quick start

```bash
cd ~/workspace/desk-chief-agent
python3 -m deskchief demo
python3 -m deskchief rules
python3 -m deskchief decide verdicts.json --quorum 7 --min-approvals 6 --min-score 70
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
reported in-band), **2** usage/input error (no traceback; secret-shaped
input refused without echo).

## Input schema (supplied data)

```json
{"_synthetic": true,
 "candidate": {"symbol": "SYNTH", "address": "SyntheticAddress111"},
 "paper_bankroll_usd": 10000, "proposed_size_usd": 50,
 "verdicts": [{"agent": "desk-risk", "verdict": "approve", "score": 80,
               "confidence": 0.9, "reasons": ["within caps"]}, "... 8 more seats"]}
```

`verdict`: approve | reject | veto | abstain | unavailable. `score` 0–100
(optional; unscored verdicts don't enter the weighted score). The Risk
seat is the verdict whose agent name contains `risk`. **No Risk verdict
→ NO_DECISION. Risk veto → REJECT, always.**

## Architecture

```
core.py         verdict parsing, quorum/score/veto rules,
                paper fill authorization (1% cap)
common.py       secret refusal, validation, paper-only envelope
cli.py          argparse subcommands, exit-code contract
langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- The chief is only as honest as the 9 verdicts supplied; it checks arithmetic and rules, not the seats' underlying data.
- Seat identity is by supplied agent name (Risk seat = name containing 'risk'); a mislabeled seat is a data problem the chief cannot detect.
- **Supplied data only.** Real use = Erik/teammates supply current data,
  or Erik approves a live connector under **his own key** — that
  connector is a named gate, not built or claimed here; the key would
  live in env/secret storage, never in this repo or chat.
- Missing required data is `unavailable` or a refusal (fail-closed),
  never estimated.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
feedback-driven adaptation, **not** ML. See `AGENT.md` for its job,
boundaries, and handoffs.
