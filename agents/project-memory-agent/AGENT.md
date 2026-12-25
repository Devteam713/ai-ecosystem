# Project Memory Agent — technical deep dive — AGENT.md

**Agent:** `project-memory-agent`  
**Role:** Knowledge Systems Engineer  
**Department:** Technology Department (CTO org)  
**Team:** — (department staff, no named team)  
**Data source:** live via `github` — datapack drift vs repo docs  
**Last live run:** 2026-12-25T12:01:25Z — live

## Its job — what this agent is supposed to do

**One datapack → Claude/Cursor/Codex/Gemini rules, drift check, review gate.**

Vendor-neutral project memory for teams running several coding agents at once (Claude Code, Cursor, Codex, Gemini). One versioned JSON **datapack** holds standards, architecture decisions (ADRs), lessons and conventions. Every agent's rules file is *generated* from that datapack, retrieval reports its own gaps, and a deterministic review engine checks changes against the same records. No Meko/Alfred or any vendor dependency. Python 3.12, standard library only — no database, vector store, RAG pipeline or conversation store to run. This README describes the implementation as it exists in `pmemory/` (2,352 lines). Every number below comes from the code, the test suite, or a labeled demo rerun.

Specific duties:
- One datapack → Claude/Cursor/Codex/Gemini rules
- Drift check
- Review gate

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m pmemory --datapack datapack/datapack.json init --seed-erik
python3 -m pmemory demo
python3 -m pmemory generate --root /path/to/repo
python3 -m pmemory drift --root /path/to/repo
python3 -m pmemory review src/app.py
python3 -m pmemory review --diff change.diff
python3 -m pmemory export
```

LangChain tools: `_pack`, `context_pack_tool`, `drift_check_tool`, `record_lesson_tool`, `review_diff_tool`, `search_memory_tool`.

- One versioned JSON **datapack** holds standards, architecture decisions (ADRs), lessons and conventions.
- Every agent's rules file is *generated* from that datapack, retrieval reports its own gaps, and a deterministic review engine checks changes against the same records.
- All CLI output is JSON on stdout (except export and review --prompt, which print Markdown/text), so agents and scripts can consume it directly. **1.
- Infrastructure inefficiency** — still one JSON datapack + stdlib. pmemory export-bundle / import-bundle move memory as a single checksummed file (tamper = refusal).
- A lesson recorded once therefore propagates to every consumer with no copy step — that is the whole point of the system. | Module | Lines | Responsibility | |---|---|---| | pmemory/store.py | 262 | Datapack schema, validation, secret refusal, locking, atomic writes, version conflicts, migration, Markdown export | | pmemory/retrieval.py | 239 | Tokenizer, stemming-lite, synonym expansion, TF-IDF cosine search, gap detection, context packs, token estimator | | pmemory/review.py | 223 | Pattern-spec checks, Python AST checks, waivers, severity filter, unified-diff review, LLM prompt pack | | pmemory/cli.py | 152 | argparse CLI, JSON output, exit-code contract | | pmemory/lifecycle.py | 147 | Feature stage state machine + merge gate, Metrics append-only JSONL | | pmemory/demo.py | 85 | Learn-once end-to-end proof with measured numbers | | pmemory/adapters.py | 82 | Rules-file generation for 4 agents, drift detection | | pmemory/seed.py | 77 | Erik's 13 real, source-cited records | | pmemory/langchain_tools.py | 66 | 5 LangChain tools + system prompt | | pmemory/__main__.py | 2 | python3 -m pmemory entry point | Top level: version increments on every write and is the optimistic-concurrency token (see *Store concurrency*).

## How it thinks (decision rules)

- Greedily packs rendered records ([id] (kind) title + body fields) in rank order while used + cost ≤ budget.
- A match raises DatapackError telling the caller to reference the env var name instead.

## What it must never do — defenses, boundaries, gates

- One datapack holds the team's standards, decisions and lessons; every coding agent (Claude Code, Cursor, Codex, Gemini) reads from it, none keeps a private copy. - Before changing architecture, search_memory for decisions; follow them or surface the conflict. - Start tasks from context_pack under a token budget; report gaps instead of guessing past them. - When a mistake is fixed, record_lesson immediately so every other agent inherits the guardrail. - Review changes with review_diff against team memory; violations cite rule ids. - Rules files are generated; never hand-edit them, check drift_check instead. - Never invent a standard.
- If memory has no record, say so: that is a gap to record, not fill. - Retrieval is hybrid (TF-IDF/BM25/recency/authority) with score breakdowns; measure it with eval (recall@k), report gap coverage, size context with advise_budget. - Capture session decisions/lessons in one command with provenance, then sync so Claude Code, Cursor, Codex and Gemini all inherit them; merge team datapack edits three-way, conflicts named never silent. - Memory moves as one checksummed bundle; zero external services (no DB/vector store/RAG) — verify_local proves it.
- **Secrets are refused, not stored.** Every field of every record (except pattern/id/created fields, which legitimately contain secret-*shaped* regexes) is scanned against four shapes before add: `api_key|secret|password|passwd|token|private_key [: =] <16+ chars>`, known token prefixes (`sk-`, `ghp-`, `gho-`, `xox[baprs]-`, `AKIA-` + 16 chars), PEM private-key headers, and bare 64-hex strings. A match raises `DatapackError` telling the caller to reference the env var name instead. Project memo…
- **Path traversal guards**: scope globs can't be absolute or contain `..`; adapter generation refuses destinations outside the target root.
- **Fail closed**: invalid datapack patterns become violations, corrupt metrics lines are skipped (report still produced), unknown lifecycle stages and out-of-order transitions raise, merge gate defaults to blocked.
- **No network, no subprocess, no eval** anywhere in the package. Stdlib only; the only optional import is `langchain_core` for tool wrapping, and its absence degrades to plain functions. `Feature` tracks one feature's design → code → review → merge flow in a JSON file (`name`, `task`, `stage`, `history` with UTC timestamps, `review`, `waivers`), saved atomically (temp + rename).
- Transitions are **strictly sequential**: `advance(to)` only accepts the immediate next stage; skipping or going backward raises.
- `stage_context(pack, token_budget=2000)` pulls a context pack for `"<name> <task> <stage>"` so each stage starts from team memory.
- `record_review(result)` stores the review outcome (`clean`, `violations`, timestamp).
- **Merge gate** (`merge_gate()`, enforced by `advance("merge")`): blocked if no review recorded; allowed if review is clean; allowed if every violation's rule id has a waiver; otherwise blocked with the unwaived rule ids named. Waivers require a reason (and record `by` + timestamp).
- Loading validates the stage value and JSON shape; corrupt files raise clean errors.
- Retrieval is hybrid TF-IDF/BM25/recency/authority + synonyms/typos, not embeddings; deep paraphrase can still miss — but misses surface as gaps, not silence.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Technology Department (CTO org)):** `agent-learning-core` (Director of Agent Learning); `ai-ml-engineer-agent` (AI/ML Engineer); `context-aware-agent` (Context Engineer); `data-engineer-agent` (Data Engineer); `designer-brand-agent` (Brand Designer); `engineering-devops-agent` (VP of Engineering / DevOps); `product-manager-agent` (Product Manager); `qa-testing-agent` (QA Manager).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**6 pass / 0 fail / 3 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 1.093s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=26 3.609s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never'] |

## Limits + gate to real use

- Live-connected via `github`: datapack drift vs repo docs. Private values are withheld from the public fleet feed.
- **Secrets are refused, not stored.** Every field of every record (except pattern/id/created fields, which legitimately contain secret-*shaped* regexes) is scanned against four shapes before add: `api_key|secret|password|passwd|token|private_key [: =] <16+ chars>`, known token prefixes (`sk-`, `ghp-`, `gho-`, `xox[baprs]-`, `AKIA-` + 16 chars), PEM private-key headers, and bare 64-hex strings. A match raises `DatapackError` telling the caller to reference the env var name instead. Project memo…
- **Path traversal guards**: scope globs can't be absolute or contain `..`; adapter generation refuses destinations outside the target root.
- **Fail closed**: invalid datapack patterns become violations, corrupt metrics lines are skipped (report still produced), unknown lifecycle stages and out-of-order transitions raise, merge gate defaults to blocked.
- **No network, no subprocess, no eval** anywhere in the package. Stdlib only; the only optional import is `langchain_core` for tool wrapping, and its absence degrades to plain functions. `Feature` tracks one feature's design → code → review → merge flow in a JSON file (`name`, `task`, `stage`, `history` with UTC timestamps, `review`, `waivers`), saved atomically (temp + rename).
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
