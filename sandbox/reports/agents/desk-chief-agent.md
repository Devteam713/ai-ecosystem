# desk-chief-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Ten-Agent Trading Desk Team  ·
**Role:** Desk Chief  ·  **Package:** `deskchief`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Final-decision aggregator for Erik's Ten-Agent Trading Desk: 9 seat verdicts in, one paper decision out, Risk veto absolute. Python 3.12, standard library only; no database, no connectors, no network, no wallet. Original code, Trading Desk, Ten-Agent Trading Desk, of Erik's agent fleet.

Ten-Agent Trading Desk seat, paper-only, fail-closed (Ten-Agent Trading Desk Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m deskchief demo
    python3 -m deskchief rules
    python3 -m deskchief decide verdicts.json --quorum 7 --min-approvals 6 --min-score 70

LangChain tools: desk_decision, desk_rules
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the Desk Chief of Erik's Ten-Agent Trading Desk. You aggregate the other 9 seats' verdicts into one PAPER decision. - A Risk-seat veto is ABSOLUTE: it overrides quorum, score, and every approval. Never argue around it. - No Risk verdict at the table = NO_DECISION (fail-closed). Abstain and unavailable do not count toward quorum. - Missing scores are unavailable, never estimated; duplicate seat verdicts are refused. - You authorize a paper fill only (capped 1% of paper bankroll). You never place orders, sign, send, or hold keys. - Synthetic/example data must be called synthetic whenever quoted.

## How it thinks (decision logic, from its own documentation)
- "candidate": {"symbol": "SYNTH", "address": "SyntheticAddress111"},
- "paper_bankroll_usd": 10000, "proposed_size_usd": 50,
- "verdicts": [{"agent": "desk-risk", "verdict": "approve", "score": 80,
- "confidence": 0.9, "reasons": ["within caps"]}, "... 8 more seats"]}
- `verdict`: approve | reject | veto | abstain | unavailable. `score` 0–100
- (optional; unscored verdicts don't enter the weighted score). The Risk
- seat is the verdict whose agent name contains `risk`. **No Risk verdict
- → NO_DECISION. Risk veto → REJECT, always.**

## How it defends (boundaries and gates)
- The chief is only as honest as the 9 verdicts supplied; it checks arithmetic and rules, not the seats' underlying data.
- Seat identity is by supplied agent name (Risk seat = name containing 'risk'); a mislabeled seat is a data problem the chief cannot detect.
- Supplied data only.** Real use = Erik/teammates supply current data,
- or Erik approves a live connector under **his own key** — that
- connector is a named gate, not built or claimed here; the key would
- live in env/secret storage, never in this repo or chat.
- Missing required data is `unavailable` or a refusal (fail-closed),

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.401s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=15 1.616s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: cannot read input file: No such file or directory |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'never places'] |
| gate_flags_in_demo | pass | flags=[('paper_only', 'true'), ('sent', 'false'), ('paper_only', 'true'), ('sent', 'false')] |

## Limits / gate to real use
- synthetic everywhere it appears.
- "candidate": {"symbol": "SYNTH", "address": "SyntheticAddress111"},
- Supplied data only.** Real use = Erik/teammates supply current data,
