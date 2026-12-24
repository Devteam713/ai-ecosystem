# Research Agent

Research briefs from sources **you supply** — local documents first,
URLs only on explicit opt-in. Extractive by design: claims are verbatim
sentences copied from your sources, every claim carries its citation
`[S#]`, contradictions are flagged unresolved, and anything missing is
reported **unavailable**, never invented. Python 3.12, standard library
only; no database, no connectors, no network unless you pass
`--fetch-urls`. Original code, no vendor branding.

The gate to real research is explicit: **Erik supplies the source
documents** (saved articles, reports, notes, exports). Nothing here
searches the web, calls an LLM, or claims to; the bundled example
documents are labeled synthetic everywhere they appear.

## Quick start

```bash
cd ~/workspace/research-agent
python3 -m researchagent demo    # labeled synthetic sample documents

# Brief from local docs (offline), Markdown to stdout or --out file:
python3 -m researchagent brief notes.md report.txt \
    --question "How did remote work affect productivity?"
python3 -m researchagent brief notes.md --format json --out brief.json

# URL list: listed as unavailable, NOT fetched, unless you opt in:
python3 -m researchagent brief notes.md --urls urls.txt
python3 -m researchagent brief notes.md --urls urls.txt --fetch-urls

python3 -m researchagent claims         notes.md report.txt   # JSON
python3 -m researchagent contradictions notes.md report.txt   # JSON
python3 -m researchagent quality        notes.md report.txt   # JSON
python3 -m unittest discover -s tests -v                      # 16 tests
```

Exit codes: **0** ok (unavailable sources/claims are reported in-band,
not errors), **2** usage/input error with a clean `error: ...` on stderr.

## Source format

Local `.md`/`.txt` files, optionally with a simple header (first lines,
`Key: value`, optionally `---` fenced); `.json` objects with a `text`
field plus the same keys. All keys optional — missing ones score
unavailable in the quality rubric, they are never assumed:

```
Title: ...        Author: ...       Date: 2025-03-01
Publisher: ...    Type: peer-reviewed journal | government | news |
                        industry report | vendor blog | ...
Peer-reviewed: yes/no    Primary: yes/no    URL: ...
```

A `# SYNTHETIC` banner (or `synthetic` in the filename) labels the
source synthetic in every output. Unreadable/missing files stay in the
coverage list as unavailable with the reason; they contribute no
claims and no citations.

**URL fetching is opt-in only.** `--urls list.txt` alone never touches
the network: each URL is listed unavailable ("not fetched"). Adding
`--fetch-urls` fetches http/https only, 15s timeout, 2MB cap, crude
HTML-to-text stripping. Fetch failures are unavailable with the error,
never replaced with invented content. LangChain tools are local-files
only, so an agent loop cannot fetch by accident.

## What the brief contains

1. **Coverage first** — sources supplied/available/unavailable, fetch
   mode, synthetic labeling, claims/groups/flags counts.
2. **Summary with confidence labels** — extractive: the verbatim
   representative claim per top group (ranked by question relevance,
   supporting sources, source quality), each with citation, locator,
   and confidence: **high** (≥3 sources, avg quality ≥65), **medium**
   (2 sources, or 1 source scoring ≥80), **low** (single weaker
   source), **low (contested)** (a contradiction flag touches the
   group). No matching claim → summary unavailable with the reason.
3. **Claim/evidence table** — claim-worthy sentences (40–320 chars with
   a number or a finding/change cue), grouped across sources by keyword
   overlap (Jaccard ≥ 0.30), verbatim evidence with `[S#]` citations.
4. **Contradiction flags** — cross-source pairs on the same topic with
   opposite direction cues (increased vs decreased) and/or a percentage
   gap >2 points and >20% relative. Both sides quoted with citations,
   status **unresolved** — flagged for a human, never adjudicated.
5. **Source quality rubric** (below), per component with its basis.
6. **Gaps and unavailable** — missing files, unfetched URLs, missing
   metadata, unresolved flags, unanswered question.
7. **Method and limits**, printed in every brief.

Design invariant: **no invented citations.** Citations can only point
at sources actually loaded, and summary points are copied sentences,
not paraphrases — if no supplied source says it, the brief doesn't.

## Source quality rubric (100 points, transparent)

| Component | Max | Basis |
|---|---|---|
| source_type | 30 | declared type: peer-reviewed/journal 30, government/official 25, news 20, industry report 18, vendor/company 12, blog/opinion 8, social/forum 3, undeclared 5 |
| named_author | 10 | `Author:` declared |
| dated | 10 | parseable `Date:` declared |
| named_publisher | 10 | `Publisher:`/`Source:` declared |
| primary_source | 10 | declared primary 10, secondary 5, undeclared 0 |
| methodology_mentioned | 10 | method/sample/respondents language in text |
| citations_present | 10 | ≥2 citation markers (URLs, `et al.`, `[n]`, DOI…) = 10, 1 = 5 |
| depth_words | 10 | body words ≥500 → 10, ≥200 → 7, ≥80 → 4, else 2 |

Grades: A ≥80, B ≥65, C ≥50, D ≥35, F <35. This scores the
**declared/visible signals in the supplied copy, not the truth** of a
source — a well-labeled source can still be wrong, and metadata is
taken at face value (a blog can declare itself a journal; verifying
that is a human step, named here rather than faked).

## Architecture

```
local files / URL list ─▶ sources.py   load + metadata header parse,
                                       unavailable-with-reason, opt-in
                                       fetch (http/https, capped)
                          ├─ claims.py        verbatim claim extraction,
                          │                   keyword grouping, evidence table
                          ├─ contradictions.py direction + % mismatch flags
                          ├─ quality.py       100-pt rubric, per-component
                          └─ brief.py         coverage + confidence summary
                                              + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

## LangChain tools

`researchagent/langchain_tools.py`: `build_research_brief(paths_csv,
question="")` (Markdown), `claim_evidence(paths_csv)`,
`check_contradictions(paths_csv)`, `score_source_quality(paths_csv)`
(JSON strings) — wrapped with `@tool` when `langchain_core` is
importable, plain functions otherwise. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) requires coverage first, exact `[S#]` citations,
confidence labels with basis, both sides of every contradiction, and
calling synthetic documents synthetic every time.

## Demo (real run on labeled synthetic documents)

`python3 -m researchagent demo` runs the pipeline on the four
`examples/synthetic_*.md` documents — **generated sample documents with
invented studies and numbers, not real research** (see
`examples/README.md`). Rerun 2026-12-24:

- 4/4 sources available, offline mode; **15 claims** extracted in
  **10 groups**; **3 contradiction flags**
- Productivity group (4 sources): journal +12% [S1], industry +11% [S2],
  government +10% [S3] vs vendor blog **−8%** [S4] → confidence
  **low (contested)**, flags X1–X3 unresolved (opposite direction on
  all three pairs; percentage mismatch vs [S1] and [S2])
- Commuting-time group: 3 sources agree (6 hours/week) → **high**
  confidence, avg quality 84.3
- Quality scores: journal **97 (A)**, government **89 (A)**, industry
  **67 (B)**, vendor blog **19 (F)** — missing author/date/publisher
  scored unavailable, listed in gaps
- Sample-data artifacts, quoted only to show the mechanics run

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
metadata/synthetic parsing, missing-file and unfetched-URL
unavailability (never invented), URL-list parsing and errors, JSON
sources, verbatim extraction with locators, `et al.`/decimal sentence
splitting, number parsing, cross-source grouping with citations,
contradiction flagging (direction + percentage) and agreeing sources
not flagged, rubric components summing to 100 with missing = 0/
unavailable, brief confidence/gaps/Markdown sections, unmatched
question → summary unavailable, every CLI subcommand + exit codes,
demo quality ordering, LangChain tools as plain functions.

## Honest limits / gates

- **Real-source gate:** Erik supplies the documents. No web search, no
  LLM summarization, no paywall/login handling is built or claimed;
  `--fetch-urls` is a plain capped fetch of URLs he lists.
- **Extractive, not semantic.** Grouping and contradiction checks are
  keyword heuristics: paraphrased agreement/disagreement with low
  keyword overlap is missed, and "no flag" is not proof of agreement.
  Claim extraction is sentence-shape based — tables, PDFs, and
  multi-sentence arguments are not understood (save text/Markdown).
- Quality scores trust declared metadata and visible signals; they do
  not verify identity, peer review, or truth. Confidence labels measure
  corroboration among supplied sources, not correctness — three copies
  of the same wrong claim still read "high" if independently supplied.
- HTML stripping on fetched pages is crude (scripts/styles/tags out,
  whitespace collapsed); navigation boilerplate can pollute claims.
- Single-machine, in-memory: right-sized for dozens of documents, not
  a corpus index. No secrets are read, stored, or needed anywhere.

## License

MIT — see LICENSE.
