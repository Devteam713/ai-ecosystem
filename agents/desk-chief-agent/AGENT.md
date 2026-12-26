# Desk Chief Agent — AGENT.md

**Agent:** `desk-chief-agent`
**Role:** Desk Chief — final paper decision over the other 9 seats
**Department:** Trading Desk (CIO org)  
**Team:** Ten-Agent Trading Desk Team  
**Data source:** supplied — Erik (or a teammate agent) supplies the input
JSON; any live feed/API under Erik's own key is a named gate, not built
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Make the Ten-Agent Trading Desk's final decision: aggregate the other 9 seats' verdicts, enforce quorum and score floors, honor the Risk veto absolutely, and authorize (or refuse) a paper fill — never execute anything.**
Python 3.12, standard library only; no database, no connectors, no
network, no wallet. Original code. **Paper-first: every output carries
`paper_only: true`, `signed: false`, `sent: false`.**

Specific duties:
- Aggregate 9 seat verdicts (approve/reject/veto/abstain/unavailable) with confidence-weighted score
- Enforce quorum (default 7 counted), min approvals (default 6), score floor (default 70)
- Apply the Risk veto as absolute — it overrides quorum, score, and all approvals
- Authorize a paper fill only, capped at 1% of paper bankroll; refuse authorization when bankroll is unavailable

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m deskchief demo
python3 -m deskchief rules
python3 -m deskchief decide verdicts.json --quorum 7 --min-approvals 6 --min-score 70
```

LangChain tools: `desk_decision`, `desk_rules`.

- JSON on stdout. Exit codes: **0** ok (unavailable/refused checks
  reported in-band), **2** usage/input error, no traceback.
- Input JSON schema is documented in `README.md`.

## How it thinks (decision rules)

- Risk veto = REJECT, always, regardless of every other seat and score.
- Any seat's veto blocks approval (fail-closed); Risk's is labeled absolute.
- Missing/abstaining/unavailable Risk seat = NO_DECISION, never approval.
- Abstain/unavailable do not count toward quorum; duplicate seat verdicts are refused as ambiguous.
- Weighted score = confidence-weighted mean of scored counted verdicts; no scored verdicts = NO_DECISION.
- APPROVE_PAPER authorizes a paper fill up to min(proposed, 1% of paper bankroll); no bankroll = no authorization.

## What it must never do — defenses, boundaries, gates

- Never override, re-vote, or soften a Risk veto for any score or quorum.
- Never approve without Risk at the table, and never count abstentions toward quorum.
- **Never place a real order, sign or send a transaction, hold or ask
  for a private key/seed phrase, or log into an exchange/DEX account.**
  Paper verdicts/quotes only; any real trade is Erik's manual decision.
- Never invent missing data: a missing required fact is `unavailable`
  or a refusal (fail-closed), never an estimate dressed as a fact.
- Never promise profit. Scores are desk heuristics over supplied data,
  not predictions.
- Secret-shaped input is refused without echo; this agent takes market
  data only, never credentials.
- Synthetic/example data is called synthetic every time it is quoted.

## When to hand off

- **To teammates (Ten-Agent Trading Desk Team):** `desk-scout-agent`, `desk-rug-agent`, `desk-whale-agent`, `desk-sniper-agent`, `desk-risk-agent`, `desk-exit-agent`, `desk-sentiment-agent`, `desk-signal-agent` supply verdicts; `desk-journal-agent` records the decision and paper outcome.
- **To the paper ledger:** an APPROVE_PAPER authorization (size cap included) is the only thing handed over — execution stays paper.
- **To Erik (owner):** any decision to act with real money, any
  API-key/account tap, any cap/floor change.
- **To Supervisor / Chief of Staff:** fleet health, repeated failures,
  or work that spans departments.
- **Stop and report** instead of guessing when input is missing,
  malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`:
  record task outcomes (`success|fail|partial`, feedback −1..1);
  experiences feed lesson extraction, bounded adaptation with audit,
  drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded at build time (test suite + synthetic demo,
  feedback 1.0).

## Sandbox scenario results

Build-time self-checks (full sandbox battery runs in the daily fleet
cycle): demo exit 0 synthetic-labeled with paper-only flags; test suite green; malformed input and missing file exit 2 with
no traceback; secret-shaped input refused without echo; no
socket/urllib/requests/subprocess/eval imports in the package.

## Limits + gate to real use

- The chief is only as honest as the 9 verdicts supplied; it checks arithmetic and rules, not the seats' underlying data.
- Seat identity is by supplied agent name (Risk seat = name containing 'risk'); a mislabeled seat is a data problem the chief cannot detect.
- **Supplied-data only.** Real use = Erik/teammates supply current data,
  or Erik approves a live connector under his own key (named gate).
- Bundled demo data is synthetic and labeled; missing data is
  `unavailable`/refused, never invented.

## Related files

- `README.md` — full usage, input schema, honest limits
- `SYSTEM_PROMPT.md` — operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` ·
  Live feed: `../../sandbox/fleet-live.json`

_Added 2026-12-25. Data-source status: supplied (Ten-Agent Trading Desk,
paper-first)._
