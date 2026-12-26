# project-memory-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** —  ·
**Role:** Knowledge Systems Engineer  ·  **Package:** `pmemory`
**Sandbox verdict:** 6 pass / 0 fail /
3 not applicable

## Purpose
Vendor-neutral project memory for teams running several coding agents at once (Claude Code, Cursor, Codex, Gemini). One versioned JSON **datapack** holds standards, architecture decisions (ADRs), lessons and conventions. Every agent's rules file is *generated* from that datapack, retrieval reports its own gaps, and a deterministic review engine checks changes against the same records. No Meko/Alfred or any vendor dependency. Python 3.12, standard library only — no database, vector store, RAG pipeline or conversation store to run.

One datapack → Claude/Cursor/Codex/Gemini rules, drift check, review gate

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m pmemory --datapack datapack/datapack.json init --seed-erik
    python3 -m pmemory demo
    python3 -m pmemory search "secrets hardcoded"
    python3 -m pmemory pack "add HTTPS client" --budget 800
    python3 -m pmemory generate --root /path/to/repo
    python3 -m pmemory drift --root /path/to/repo
    python3 -m pmemory review src/app.py
    python3 -m pmemory review --diff change.diff
    python3 -m pmemory add-lesson "Title" --broke ... --fix ... --guardrail ... --agent "Claude Code" --forbid 'verify
    python3 -m pmemory export
    python3 -m pmemory demo` runs the full loop in a temp directory:

LangChain tools: _pack, advise_budget_tool, capture_tool, context_pack_tool, drift_check_tool, eval_retrieval_tool, gap_report_tool, record_lesson_tool, review_diff_tool, search_memory_tool
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the project-memory agent. One datapack holds the team's standards, decisions and lessons; every coding agent (Claude Code, Cursor, Codex, Gemini) reads from it, none keeps a private copy. - Before changing architecture, search_memory for decisions; follow them or surface the conflict. - Start tasks from context_pack under a token budget; report gaps instead of guessing past them. - When a mistake is fixed, record_lesson immediately so every other agent inherits the guardrail. - Review changes with review_diff against team memory; violations cite rule ids. - Rules files are generated; never hand-edit them, check drift_check instead. - Never invent a standard. If memory has no record, say so: that is a gap to record, not fill. - Retrieval is hybrid (TF-IDF/BM25/recency/authority) with score breakdowns; measure it with eval (recall@k), report gap coverage, size context with advise_budget. - Capture session decisions/lessons in one command with provenance, then sync so Claude Code, Cursor, Codex and Gemini all inherit them; merge team datapack edits three-way, conflicts named never silent. - Memory moves as one checksummed bundle; zero external services (no DB/vector store/RAG)

## How it thinks (decision logic, from its own documentation)
- "project": "Erik projects (Sentenial-X et al.)",
- "standards": [], "decisions": [], "lessons": [], "conventions": []
- `version` increments on every write and is the optimistic-concurrency
- token (see *Store concurrency*). Record ids are
- `<kind-singular>-<slug-of-title, ≤48 chars>-<6 hex chars>`; on collision a
- 4-hex suffix is appended. Every record gets `id` and `created`
- (ISO date) automatically. `all_records()` flattens the four lists and
- tags each record with `kind` (`standard`/`decision`/`lesson`/`convention`).
- Field-weighted TF-IDF cosine similarity, computed per query over the
- (scope-filtered) record set — no persisted index, which is fine at
- datapack scale and means the index can never be stale:
- Document term counts: **title ×3, tags ×2, body ×1** (body = title,
- text, decision, context, broke, fix, guardrail, rationale,
- Term weight: `(1 + ln(tf)) · idf`, where

## How it defends (boundaries and gates)
- `Feature` tracks one feature's design → code → review → merge flow in a
- JSON file (`name`, `task`, `stage`, `history` with UTC timestamps,
- `review`, `waivers`), saved atomically (temp + rename).
- Transitions are **strictly sequential**: `advance(to)` only accepts
- the immediate next stage; skipping or going backward raises.
- `stage_context(pack, token_budget=2000)` pulls a context pack for
- `"<name> <task> <stage>"` so each stage starts from team memory.
- `record_review(result)` stores the review outcome (`clean`,
- Merge gate** (`merge_gate()`, enforced by `advance("merge")`):
- blocked if no review recorded; allowed if review is clean; allowed
- if every violation's rule id has a waiver; otherwise blocked with
- the unwaived rule ids named. Waivers require a reason (and record
- Loading validates the stage value and JSON shape; corrupt files

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 1.087s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=43 4.406s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | not_applicable | no documented file-input command |
| empty_input | not_applicable | no documented file-input command |
| secret_shaped | not_applicable | no documented file-input command |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never'] |

## Limits / gate to real use
_Supplied-data agent: real use needs Erik to supply real exports/records; synthetic demo data is labeled and never presented as real._
