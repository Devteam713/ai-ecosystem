# Sentiment Agent

Transparent **lexicon-based** sentiment scoring of text/headlines **you
supply**: a published finance-flavored word list with hand-set weights,
negation and intensifier rules, per-document scores with the exact word
hits that produced them, an aggregate sentiment index over time from a
supplied corpus, and a per-source breakdown. Python 3.12, standard
library only; no database, no connectors, no network, **no live news
feed and no ML model** — every score is a labeled heuristic. Original
code. Team 5 (Trading Research) of Erik's agent fleet.

**Paper/education only.** Sentiment here is word counting with stated
rules; it does not read sarcasm, context, or truth, does not predict
price direction, and is not a trading signal, investment advice, or a
profit promise. The gate to real numbers is explicit: **Erik supplies
the text/corpus** (export, spreadsheet, paste) and this scores it. The
bundled example corpus is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/sentiment-agent
python3 -m sentiment demo                                # labeled synthetic corpus
python3 -m sentiment score --text "Shares surge after earnings beat"
python3 -m sentiment analyze path/to/headlines.csv       # index + time + sources
python3 -m sentiment analyze path/to/headlines.csv --documents
python3 -m sentiment report  path/to/headlines.csv       # Markdown (--format json, --out)
python3 -m sentiment lexicon                             # full published word lists
python3 -m unittest discover -s tests -v                 # 11 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable pieces reported in-band), **2** usage/input error.

## Architecture

```
text / corpus CSV-JSON ─▶ lexicon.py  published POSITIVE/NEGATIVE weights,
                                      negators, intensifiers, score_text()
                          corpus.py   ingest (date/headline/source aliases),
                                      aggregate index, by-day, by-source
                          report.py   Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  2 tools (plain functions if langchain_core absent)
learning.py       Agent Learning Core feedback hook (see LEARNING.md)
```

Design invariant: **coverage before conclusions, heuristic always
labeled.** Results carry documents scored, date range, sources,
mapped/missing fields, skipped rows, small-corpus/single-source caveats,
and the synthetic label when present. No date column → time series is
`{"available": false, "reason": ...}`, never fabricated.

## Input schema

Corpus CSV/JSON with columns (aliases auto-detected): `date`
(time/timestamp/published), `text` (headline/title/body/content/post),
`source` (outlet/publisher/author/channel). `#` comment lines skipped
(`# SYNTHETIC` labels sample data), delimiters sniffed, JSON list or
`{"documents": [...]}` accepted (`"_synthetic": true` labels it).

## Scoring method (and its limits)

- Raw score = sum of lexicon weights (e.g. `surge +2`, `crash −3`,
  `growth +1`, `weak −1`; full lists via `python3 -m sentiment lexicon`).
- Negation (`not/no/never/...`) flips the next scored word within 3
  tokens. Intensifiers scale (`sharply/very ×1.5`, `massively ×2`,
  `slightly/mildly ×0.5`), before or immediately after the scored word.
- Normalized score = `raw / sqrt(raw² + 4)` ∈ (−1, 1); label positive
  > 0.15, negative < −0.15, else neutral. Every hit is returned with
  word, weight, applied value, negation/intensifier flags.
- Aggregate index = mean normalized score over the supplied corpus
  (overall, per day, per source), with positive/negative/neutral shares.

Honest caveats baked into output:

- **Heuristic, not ML.** Weights are hand-set and published; there is no
  training, no embeddings, no sarcasm/irony/context handling, English
  finance vocabulary only. "Not bad" and quoted speech will mislead it.
- Index describes the **supplied corpus only** — source selection bias
  is the supplier's; small (<30 docs) and single-source corpora are
  flagged as caveats.
- Sentiment ≠ price direction. Nothing here is a signal or advice.

## LangChain tools

`sentiment/langchain_tools.py`: `score_supplied_text(text)`,
`analyze_supplied_corpus(path)` — JSON strings, `@tool`-wrapped when
`langchain_core` is importable. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) requires heuristic labeling, coverage citation, and
calling synthetic data synthetic.

## Demo (real run on labeled synthetic data)

`python3 -m sentiment demo` on `examples/synthetic_headlines.csv` —
**60 invented headlines about invented companies from invented sources
(seed 11), not real news**: positive → negative → recovering mood arc.
Rerun 2026-12-24:

- 60 documents, 2026-01-05..2026-01-19, 3 synthetic sources
- Aggregate index **+0.0812** (median 0.0); 41.7% positive / 33.3%
  negative / 25.0% neutral
- By source: Sample News Network **+0.344** (18 docs), Example Gazette
  +0.066 (18), Synthetic Wire **−0.105** (24) — source mix moves the index
- Daily index starts +0.399 (2026-01-05) and ends +0.256 (2026-01-19),
  tracking the generated mood arc

All sample-corpus arithmetic; no live feed, no ML claim, no prediction.

## Testing

11 tests, `python3 -m unittest discover -s tests`: positive/negative/
neutral scoring, negation flip, intensifier scaling (before/after),
hit transparency + heuristic label, published lexicon sign sanity,
corpus aggregate/time/source breakdown + small-corpus caveat, missing
date → time series unavailable, JSON corpus + synthetic label, ingest
errors, CLI demo/score/exit codes, LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik supplies the corpus. No news/social connector
  is built or claimed; adding one is a separate, explicitly-approved
  step with its own credentials/terms.
- **Paper/education only:** no orders, no advice, no profit promises,
  no price-direction claims.
- English lexicon only; no entity/ticker extraction, no deduplication,
  no bot/spam filtering — corpus quality is the supplier's problem and
  is surfaced via coverage/caveats, not hidden.

## License

MIT — see LICENSE.
