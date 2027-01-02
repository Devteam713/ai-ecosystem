# Agent Memory System

Shared memory for agentic apps that solves the three problems holding
them back — built as an extension of Project Memory (`pmemory`), not a
replacement: import a pmemory datapack once, then every agent and tool
reads/writes the same single store.

Python 3.10+, **standard library only** (sqlite3 + FTS5). No database
server, vector store, RAG pipeline, conversation store, or network
service to run or pay for. `verify-local` proves it by scanning imports.

## The three problems

**1. Retrieval quality paradox** — poor recall whether context is too
small or too large, with no way to see the gaps.
- Hybrid TF-IDF + BM25 scoring, synonym expansion, bounded
  authority/recency multiplier, and a **score breakdown on every result**.
- Every search reports **term coverage %, uncovered terms, confidence,
  and an abstention flag** when evidence is weak — memory says "I can't
  answer this, capture a record for X" instead of returning plausible
  noise.
- `pack` quantifies the paradox: relevance mass captured vs token
  budget, a budget curve (200–4000), `too_small` / `too_large` /
  `right_sized` verdict, and the smallest budget capturing ≥90% mass.
- Every search is logged; **`gap-ledger`** aggregates what agents asked
  that memory could not answer, with capture suggestions. The gaps are
  a report, not a mystery.

**2. Context silos** — every agent and tool relearning in isolation.
- Scopes: `global` / `project:<name>` / `agent:<id>` (private). An agent
  sees global + its project + its own private records — **never another
  agent's private records** (eval-tested).
- **Promotion** out of a private scope requires explicit approval;
  private context never leaks by default.
- **Handoff packets**: agent A hands context + record references to
  agent B; accepting lands it in B's private scope as an episode.
  Explicit transfer, no silent sharing.
- **Change feed** (`feed --since <seq>`): any agent polls what changed
  in its visible scopes since its last cursor.
- Same-title/different-body writes are flagged as **conflicts**, never
  silent overwrites; updates use **supersede chains**.

**3. Infrastructure inefficiency** — a stitched stack of database +
vector store + RAG + memory + conversation stores.
- **One file**: a single SQLite database (DELETE journal, no sidecars).
- Content-hash **dedup**, FTS5 index maintained in the same file.
- **Checksummed single-file bundle** export/import (tamper = refusal).
- `cost` reports packed vs naive full-dump tokens (chars/4 estimates,
  labeled) and optional money saved at your price.
- Secret-shaped input is refused, never stored or echoed.

## Quick start

```bash
cd agent-memory-system
python3 -m agentmemory --db memory.db init
# extend Project Memory: import an existing pmemory datapack
python3 -m agentmemory --db memory.db import-datapack ../project-memory-agent/datapack/datapack.json --project erik
python3 -m agentmemory --db memory.db search "secrets hardcoded" --agent flint --project erik
python3 -m agentmemory --db memory.db pack "deploy sentenial-x" --budget 400 --agent flint --project erik
python3 -m agentmemory --db memory.db gaps "quantum pricing" --agent flint --project erik
python3 -m agentmemory --db memory.db gap-ledger
python3 -m agentmemory --db memory.db add "Lesson title" --body "..." --scope project:erik --kind lesson --author flint
python3 -m agentmemory --db memory.db feed --since 0 --agent beta --project erik
python3 -m agentmemory --db memory.db cost "secrets in chat" "deploy" --agent flint --project erik
python3 -m agentmemory eval            # labeled recall/gap/silo eval
python3 -m agentmemory verify-local    # stdlib-only, zero network proof
python3 -m unittest discover -s tests  # 21 tests
```

All CLI output is JSON. Exit codes: 0 ok, 1 error, 2 approval gate
(e.g. promote without `--approved`).

## Verified (2026-12-31)

- Tests **21/21**; stage-tested from clean unzip.
- Eval (small-n labeled set, harness is the point): recall@1/@3/@5
  **1.0**, MRR 1.0, gap abstention **2/2**, silo isolation holds
  (beta cannot see alpha's private record; alpha sees its own).
- Real bridge run: imported Erik's Project Memory datapack
  (13 records: 8 standards, 2 decisions, 2 lessons, 1 convention) into
  one 82 KB file; "secrets hardcoded credentials" ranked
  *No secrets in chat, markdown, or code* first with breakdown;
  a true-gap query abstained naming uncovered terms; `cost` over
  3 tasks @400 budget: 2,142 naive → 349 packed estimated tokens
  (**83.7% saved**, chars/4 estimate).

## Honest limits

- Lexical retrieval (TF-IDF/BM25 + synonyms), not embeddings — paraphrase
  recall is bounded by vocabulary overlap; the gap ledger is how you
  see and fix that. No ML claim.
- Scoring scans visible records in-process: right-sized for
  thousands–tens of thousands of records, not a web-scale index.
  FTS5 index is maintained for candidate narrowing as corpora grow.
- Single-writer serialization via SQLite locking (busy_timeout 5s);
  multi-host sharing is bundle export/import, not a server — by design.
- Token counts are chars/4 estimates, always labeled.
- Nothing pushed, nothing deployed; local store only. Sharing the file
  or bundle beyond this machine is the owner's call.
