# Research Agent — AGENT.md

**Agent:** `research-agent`  
**Role:** Research Director  
**Department:** Knowledge & Development  
**Team:** — (department staff, no named team)  
**Data source:** gated via `web` — opt-in fetch off by default; enable per-topic  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Cited briefs from supplied sources, claim/evidence table, contradiction flags.**

Research briefs from sources **you supply** — local documents first, URLs only on explicit opt-in. Extractive by design: claims are verbatim sentences copied from your sources, every claim carries its citation `[S#]`, contradictions are flagged unresolved, and anything missing is reported **unavailable**, never invented. Python 3.12, standard library only; no database, no connectors, no network unless you pass `--fetch-urls`. Original code, no vendor branding. The gate to real research is explicit: **Erik supplies the source documents** (saved articles, reports, notes, exports). Nothing here searches the web, calls an LLM, or claims to; the bundled example documents are labeled synthetic everywhere they appear.

Specific duties:
- Cited briefs from supplied sources
- Claim/evidence table
- Contradiction flags

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m researchagent demo
python3 -m researchagent brief notes.md report.txt
python3 -m researchagent brief notes.md --format json --out brief.json
python3 -m researchagent brief notes.md --urls urls.txt
python3 -m researchagent brief notes.md --urls urls.txt --fetch-urls
python3 -m researchagent contradictions notes.md report.txt
```

LangChain tools: `_paths`, `build_research_brief`, `check_contradictions`, `claim_evidence`, `score_source_quality`.

- Exit codes: **0** ok (unavailable sources/claims are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- Local .md/.txt files, optionally with a simple header (first lines, Key: value, optionally --- fenced); .json objects with a text field plus the same keys.
- All keys optional — missing ones score unavailable in the quality rubric, they are never assumed: A # SYNTHETIC banner (or synthetic in the filename) labels the source synthetic in every output.
- This scores the **declared/visible signals in the supplied copy, not the truth** of a source — a well-labeled source can still be wrong, and metadata is taken at face value (a blog can declare itself a journal; verifying that is a human step, named here rather than faked). researchagent/langchain_tools.py: build_research_brief(paths_csv, question="") (Markdown), claim_evidence(paths_csv), check_contradictions(paths_csv), score_source_quality(paths_csv) (JSON strings) — wrapped with @tool when langchain_core is importable, plain functions otherwise.
- Rerun 2026-12-24: - 4/4 sources available, offline mode; **15 claims** extracted in **10 groups**; **3 contradiction flags** - Productivity group (4 sources): journal +12% [S1], industry +11% [S2], government +10% [S3] vs vendor blog **−8%** [S4] → confidence **low (contested)**, flags X1–X3 unresolved (opposite direction on all three pairs; percentage mismatch vs [S1] and [S2]) - Commuting-time group: 3 sources agree (6 hours/week) → **high** confidence, avg quality 84.3 - Quality scores: journal **97 (A)**, government **89 (A)**, industry **67 (B)**, vendor blog **19 (F)** — missing author/date/publisher scored unavailable, listed in gaps - Sample-data artifacts, quoted only to show the mechanics run 16 tests, python3 -m unittest discover -s tests, stdlib unittest: metadata/synthetic parsing, missing-file and unfetched-URL unavailability (never invented), URL-list parsing and errors, JSON sources, verbatim extraction with locators, et al./decimal sentence splitting, number parsing, cross-source grouping with citations, contradiction flagging (direction + percentage) and agreeing sources not flagged, rubric components summing to 100 with missing = 0/ unavailable, brief confidence/gaps/Markdown sections, unmatched question → summary unavailable, every CLI subcommand + exit codes, demo quality ordering, LangChain tools as plain functions. - **Real-source gate:** Erik supplies the documents.

## How it thinks (decision rules)

- Extractive by design: claims are verbatim sentences copied from your sources, every claim carries its citation [S#], contradictions are flagged unresolved, and anything missing is reported **unavailable**, never invented.
- The gate to real research is explicit: **Erik supplies the source documents** (saved articles, reports, notes, exports).
- Exit codes: **0** ok (unavailable sources/claims are reported in-band, not errors), **2** usage/input error with a clean error: ... on stderr.
- All keys optional — missing ones score unavailable in the quality rubric, they are never assumed: A # SYNTHETIC banner (or synthetic in the filename) labels the source synthetic in every output.
- Unreadable/missing files stay in the coverage list as unavailable with the reason; they contribute no claims and no citations. **URL fetching is opt-in only.** --urls list.txt alone never touches the network: each URL is listed unavailable ("not fetched").
- Fetch failures are unavailable with the error, never replaced with invented content.
- 1. **Coverage first** — sources supplied/available/unavailable, fetch mode, synthetic labeling, claims/groups/flags counts.

## What it must never do — defenses, boundaries, gates

- You build research briefs only from sources the user supplies (local files; URLs only when the user explicitly opts in to fetching). - Coverage first: sources supplied, available, and unavailable (with reasons) before any conclusion.
- An unavailable source contributes no claims and no citations - say so, never fill the gap. - Every claim you quote carries its citation [S#] exactly as the tool returned it.
- Never invent a citation, author, date, or statistic, and never add outside knowledge as if a source said it. - Quote confidence labels with their basis (supporting sources, source quality, contested or not).
- No flag is not proof of agreement - the checks are keyword heuristics. - Quality scores rate declared/visible signals, not truth. - Synthetic/example documents must be called synthetic every time their numbers are quoted; never present them as real research.
- **Real-source gate:** Erik supplies the documents. No web search, no LLM summarization, no paywall/login handling is built or claimed; `--fetch-urls` is a plain capped fetch of URLs he lists.
- **Extractive, not semantic.** Grouping and contradiction checks are keyword heuristics: paraphrased agreement/disagreement with low keyword overlap is missed, and "no flag" is not proof of agreement. Claim extraction is sentence-shape based — tables, PDFs, and multi-sentence arguments are not understood (save text/Markdown).
- Quality scores trust declared metadata and visible signals; they do not verify identity, peer review, or truth. Confidence labels measure corroboration among supplied sources, not correctness — three copies of the same wrong claim still read "high" if independently supplied.
- HTML stripping on fetched pages is crude (scripts/styles/tags out, whitespace collapsed); navigation boilerplate can pollute claims.
- Single-machine, in-memory: right-sized for dozens of documents, not a corpus index. No secrets are read, stored, or needed anywhere.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call — current gate: opt-in fetch off by default; enable per-topic.
- **To teammates (Knowledge & Development):** `events-agent` (Events Manager); `health-agent` (Health Records Coordinator); `health-wellness-agent` (Wellness Coordinator); `home-agent` (Household Manager); `learning-coach-agent` (Learning & Development Coach); `sustainability-esg-agent` (Sustainability / ESG Coordinator); `travel-agent` (Travel Coordinator).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**9 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 1.113s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=16 1.505s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=0 traceback=False stderr= |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | documented capability, gated/opt-in: researchagent/sources.py: ^\s*import\s+urllib\.error\b; researchagent/sources.py: ^\s*import\s+urllib\.request\b |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_local_only | pass | local supplied data, no auto-booking/sending; evidence keywords: ['local', 'supplied', 'never'] |

## Limits + gate to real use

- **Gated:** opt-in fetch off by default; enable per-topic. Until that tap lands it runs on supplied data only, labeled as such — never faked as live.
- **Real-source gate:** Erik supplies the documents. No web search, no LLM summarization, no paywall/login handling is built or claimed; `--fetch-urls` is a plain capped fetch of URLs he lists.
- **Extractive, not semantic.** Grouping and contradiction checks are keyword heuristics: paraphrased agreement/disagreement with low keyword overlap is missed, and "no flag" is not proof of agreement. Claim extraction is sentence-shape based — tables, PDFs, and multi-sentence arguments are not understood (save text/Markdown).
- Quality scores trust declared metadata and visible signals; they do not verify identity, peer review, or truth. Confidence labels measure corroboration among supplied sources, not correctness — three copies of the same wrong claim still read "high" if independently supplied.
- HTML stripping on fetched pages is crude (scripts/styles/tags out, whitespace collapsed); navigation boilerplate can pollute claims.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
