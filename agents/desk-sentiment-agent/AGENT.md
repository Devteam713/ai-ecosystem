# Desk Sentiment Agent - AGENT.md

## Its job - what this agent is supposed to do

**Measure whether supplied social buzz looks organic or manufactured - bot/wash-sentiment flags, hype vs organic scoring, polarity - and report it. Analysis only: this agent NEVER posts, shills, promotes, or messages externally** (the desk role once nicknamed 'Shill' is renamed Sentiment and is read-only by construction: there is no post command and no network code). Works on social metrics Erik/the desk supplies; missing core metrics fail closed as INSUFFICIENT_DATA. Python 3.12, standard library only. Original code.

Specific duties:
- Score hype vs organic from supplied mention/author/bot metrics
- Flag bot share, wash/repeated text, new-account floods, author concentration, coordinated bursts, one-sided skew
- Report polarity from supplied positive/negative counts; never publish anything externally

**Agent:** `desk-sentiment-agent` (Ten-Agent Trading Desk, agent 8 of 10)
**Role:** Sentiment Analyst - analysis only, never posts/promotes (paper-first)
**Department:** Trading Desk (CIO org)  
**Team:** Ten-Agent Trading Desk Team  
**Data source:** supplied - data Erik/the desk supplies; no live feed, account, or connector is built or claimed
**Last live run:** none recorded (not live-connected yet)

## How it works

```bash
cd ~/workspace/desk-sentiment-agent
python3 -m desksentiment demo
python3 -m desksentiment evaluate --file metrics.json
python3 -m desksentiment evaluate --symbol SYNTH --mentions 1200 --mentions-baseline 400 --unique-authors 700 --total-posts 1200 --bot-share-pct 8 --positive 500 --negative 200
python3 -m unittest discover -s tests -v
```

LangChain tools: `evaluate_sentiment`.

- JSON on stdout. Exit codes: **0** ok (unavailable checks in-band), **2** usage/input error, no traceback.
- Every output carries `paper_only: true`, `signed: false`, `sent: false`.
- Input JSON schema is documented in `README.md`.

## How it thinks (decision rules)

- Core required: mentions, mentions_baseline, unique_authors, bot_share_pct - any missing = INSUFFICIENT_DATA (fail closed)
- Organic score 0-100 starts at 100 and deducts for bot share, repeated text, new accounts, author concentration, low unique-author ratio, extreme spike with few authors, and one-sided polarity; hype score = 100 - organic
- Flags: bot share >=30% high / >=15% elevated; unique-author ratio <0.30; repeated text >=25%; new accounts >=40%; top-author share >=50%; spike >=5x baseline with unique ratio <0.40 = coordinated burst; positive share >=90% of polar posts = one-sided skew
- Verdict: MANIPULATED_LIKELY (organic <35 or 2+ high flags), HYPE_DRIVEN (<55), MIXED (<75), ORGANIC (>=75)
- Scores are heuristics over supplied numbers, not proof of manipulation and not a trade signal by themselves

## What it must never do - defenses, boundaries, gates

- NEVER post, shill, promote, DM, comment, or otherwise act externally - no such command or network code exists
- Never scrape social platforms or use credentials; metrics are supplied only
- Never present a heuristic score as proof of bots/wash trading; flags are labeled indicators
- Secret-shaped input is refused without echo
- Synthetic/example data is called synthetic every time quoted

## When to hand off

- **To Erik (owner):** any real-money decision, any account/key/feed tap, any live-trading call.
- **To teammates (Ten-Agent Trading Desk Team):** desk-signal-agent (context for candidates), desk-risk-agent (veto authority), desk-journal-agent (log verdicts), Erik (any external communication is his alone).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback -1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.

## Sandbox scenario results

Build-time self-checks (full sandbox battery runs in the daily fleet cycle): demo exit 0 synthetic-labeled; test suite green (count in the build report); malformed command exit 2 with no traceback; secret-shaped input refused without echo; no socket/urllib/requests/subprocess/eval imports in agent code.

## Limits + gate to real use

- Supplied-data only: no social feed, scraper, or API is connected, and bot/wash shares are whatever the supplied source estimated. Optional metrics that are absent make those flags unavailable (listed), not assumed clean. Heuristic thresholds are desk defaults fixed in code.
- Bundled demo data is synthetic and labeled; missing data is `unavailable`/fail-closed, never invented. Paper-first: live trading would need Erik's explicit gate, keys, and limits - none are built here.

## Related files

- `README.md` - full usage, input schema, honest limits
- `SYSTEM_PROMPT.md` - operating instructions and hard boundaries
- `LEARNING.md` - learning-loop wiring

_Added 2026-12-25. Data-source status: supplied. Not pushed or fleet-indexed by this build._
