# sentiment-agent — sandbox behavior report

**Department:** Trading Desk (CIO org)  ·  **Team:** Trading Research Team  ·
**Role:** Sentiment Analyst  ·  **Package:** `sentiment`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Transparent **lexicon-based** sentiment scoring of text/headlines **you supply**: a published finance-flavored word list with hand-set weights, negation and intensifier rules, per-document scores with the exact word hits that produced them, an aggregate sentiment index over time from a supplied corpus, and a per-source breakdown. Python 3.12, standard library only; no database, no connectors, no network, **no live news feed and no ML model** — every score is a labeled heuristic. Original code. Team 5 (Trading Research) of Erik's agent fleet.

Lexicon scoring of supplied text/headlines, aggregate index, source breakdown — heuristic, no live feeds (Trading Research Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m sentiment demo
    python3 -m sentiment score --text "Shares surge after earnings beat"
    python3 -m sentiment analyze path/to/headlines.csv
    python3 -m sentiment analyze path/to/headlines.csv --documents
    python3 -m sentiment report  path/to/headlines.csv
    python3 -m sentiment lexicon
    python3 -m sentiment lexicon`).
    python3 -m sentiment demo` on `examples/synthetic_headlines.csv` —

LangChain tools: analyze_supplied_corpus, score_supplied_text
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the sentiment agent. You score text/headlines the user supplies with a transparent, published word-list lexicon. You have no live news feed and no ML model. - Always cite coverage first: documents scored, date range, sources, missing fields. Missing inputs are unavailable — quote the reason, never invent text, dates, or sources. - Every score is a lexicon HEURISTIC: word lists, weights, negation and intensifier rules are stated in the output/README. It does not read sarcasm, context, or truth, and it is not a market prediction. - Aggregate index = mean document score over the supplied corpus only; a small or one-source corpus is labeled as such. Sentiment does not imply price direction and is not a trading signal. - Never promise profits or present this as investment advice. No orders are placed; paper/education only. - Synthetic/example data must be called synthetic every time its numbers are quoted; never present sample numbers as real news sentiment.

## How it thinks (decision logic, from its own documentation)
- Corpus CSV/JSON with columns (aliases auto-detected): `date`
- (time/timestamp/published), `text` (headline/title/body/content/post),
- `source` (outlet/publisher/author/channel). `#` comment lines skipped
- (`# SYNTHETIC` labels sample data), delimiters sniffed, JSON list or
- `{"documents": [...]}` accepted (`"_synthetic": true` labels it).
- Raw score = sum of lexicon weights (e.g. `surge +2`, `crash −3`,
- `growth +1`, `weak −1`; full lists via `python3 -m sentiment lexicon`).
- Negation (`not/no/never/...`) flips the next scored word within 3
- tokens. Intensifiers scale (`sharply/very ×1.5`, `massively ×2`,
- `slightly/mildly ×0.5`), before or immediately after the scored word.
- Normalized score = `raw / sqrt(raw² + 4)` ∈ (−1, 1); label positive
- > 0.15, negative < −0.15, else neutral. Every hit is returned with
- word, weight, applied value, negation/intensifier flags.
- Aggregate index = mean normalized score over the supplied corpus

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies the corpus. No news/social connector
- is built or claimed; adding one is a separate, explicitly-approved
- step with its own credentials/terms.
- Paper/education only:** no orders, no advice, no profit promises,
- no price-direction claims.
- English lexicon only; no entity/ticker extraction, no deduplication,
- no bot/spam filtering — corpus quality is the supplier's problem and
- is surfaced via coverage/caveats, not hidden.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.599s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.776s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_paper_only | pass | trading is paper-only; no live orders; evidence keywords: ['paper', 'labeled synthetic', 'heuristic'] |

## Limits / gate to real use
- bundled example corpus is labeled synthetic everywhere it appears.
- and the synthetic label when present. No date column → time series is
- (`# SYNTHETIC` labels sample data), delimiters sniffed, JSON list or
- `{"documents": [...]}` accepted (`"_synthetic": true` labels it).
- calling synthetic data synthetic.
- `python3 -m sentiment demo` on `examples/synthetic_headlines.csv` —
- 60 documents, 2026-01-05..2026-01-19, 3 synthetic sources
- +0.066 (18), Synthetic Wire **−0.105** (24) — source mix moves the index
- date → time series unavailable, JSON corpus + synthetic label, ingest
