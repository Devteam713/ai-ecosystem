# Desk Sentiment Agent

**Measure whether supplied social buzz looks organic or manufactured - bot/wash-sentiment flags, hype vs organic scoring, polarity - and report it. Analysis only: this agent NEVER posts, shills, promotes, or messages externally** (the desk role once nicknamed 'Shill' is renamed Sentiment and is read-only by construction: there is no post command and no network code). Works on social metrics Erik/the desk supplies; missing core metrics fail closed as INSUFFICIENT_DATA. Python 3.12, standard library only. Original code.

**Paper-first - hard boundary.** Department: Trading Desk. Team: Ten-Agent Trading Desk (agent 8 of 10). Nothing here places, signs, sends, or posts anything; every output carries `paper_only: true`, `signed: false`, `sent: false`. Nothing is a profit promise. The bundled example is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/desk-sentiment-agent
python3 -m desksentiment demo
python3 -m desksentiment evaluate --file metrics.json
python3 -m desksentiment evaluate --symbol SYNTH --mentions 1200 --mentions-baseline 400 --unique-authors 700 --total-posts 1200 --bot-share-pct 8 --positive 500 --negative 200
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable checks reported in-band), **2** usage/input error (no traceback; secret-shaped input refused without echo).

## Input schema (supplied data)

```json
{"symbol":"SYNTH","mentions":1200,"mentions_baseline":400,"unique_authors":700,"total_posts":1200,"bot_share_pct":8,"repeated_text_share_pct":5,"new_account_share_pct":12,"top_author_share_pct":18,"positive":500,"negative":200,"neutral":300}
```

Missing required data fails closed (veto / unavailable / refused verdict in-band), never an invented default.

## Decision rules

- Core required: mentions, mentions_baseline, unique_authors, bot_share_pct - any missing = INSUFFICIENT_DATA (fail closed)
- Organic score 0-100 starts at 100 and deducts for bot share, repeated text, new accounts, author concentration, low unique-author ratio, extreme spike with few authors, and one-sided polarity; hype score = 100 - organic
- Flags: bot share >=30% high / >=15% elevated; unique-author ratio <0.30; repeated text >=25%; new accounts >=40%; top-author share >=50%; spike >=5x baseline with unique ratio <0.40 = coordinated burst; positive share >=90% of polar posts = one-sided skew
- Verdict: MANIPULATED_LIKELY (organic <35 or 2+ high flags), HYPE_DRIVEN (<55), MIXED (<75), ORGANIC (>=75)
- Scores are heuristics over supplied numbers, not proof of manipulation and not a trade signal by themselves

## Architecture

```
desksentiment/core.py   decision logic (pure stdlib arithmetic)
desksentiment/cli.py    argparse subcommands, exit-code contract
desksentiment/langchain_tools.py  tools (plain functions if langchain_core absent)
learning.py     Agent Learning Core feedback hook (see LEARNING.md)
```

## Honest limits / gate to real use

- Supplied-data only: no social feed, scraper, or API is connected, and bot/wash shares are whatever the supplied source estimated. Optional metrics that are absent make those flags unavailable (listed), not assumed clean. Heuristic thresholds are desk defaults fixed in code.
- Paper-first: any live feed, account, or order path is a named gate for Erik, not built or claimed here; keys would live in env/secret storage, never in this repo or chat.

## Learning

Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: feedback-driven adaptation, **not** ML. See `AGENT.md` for its job, boundaries, and handoffs.
