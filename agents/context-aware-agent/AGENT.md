# Context-Aware Agent — AGENT.md

**Agent:** `context-aware-agent`  
**Role:** Context Engineer  
**Department:** Technology Department (CTO org)  
**Team:** — (department staff, no named team)  
**Data source:** live via `sandbox` — fleet context signals from supervision state  
**Last live run:** 2026-12-25T12:01:25Z — live

## Its job — what this agent is supposed to do

**Signal snapshot/freshness/conflicts, relevance context packs, suggestions.**

Situational context for an agent, from signals Erik supplies locally: time/timezone, calendar events, a location label, the active project, recent notes/messages files, and device/battery state. Every source is **opt-in**, every signal carries **age + TTL + a stale flag**, conflicts are flagged instead of silently resolved, relevance packs fit a token budget, proactive suggestions are deterministic rules that cite their signal, and secret shapes are redacted on ingest and again in packs. Original code, no vendor branding. Python 3.12, **standard library only** (`ctxagent/`, 885 lines). Same conventions as project-memory-agent: `python3 -m <pkg>` CLI with JSON on stdout, LangChain tools that degrade to plain functions, `unittest`, honest limits below. **No live feeds are claimed.** Input is file/JSON ingest and the CLI only. Connecting a live calendar, location, or device feed is a gate Erik connects himself; until then the agent works from what he supplies and labels how old it is.

Specific duties:
- Signal snapshot/freshness/conflicts
- Relevance context packs
- Suggestions

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m ctxagent init --timezone America/Chicago
python3 -m ctxagent sources
python3 -m ctxagent sources --enable calendar
python3 -m ctxagent sources --enable location --enable project
python3 -m ctxagent ingest examples/sample_calendar.json
python3 -m ctxagent ingest examples/sample_signals.json
python3 -m ctxagent snapshot
python3 -m ctxagent suggest
python3 -m ctxagent demo
```

LangChain tools: `_store`, `context_pack`, `context_snapshot`, `suggestions`.

- Same conventions as project-memory-agent: python3 -m <pkg> CLI with JSON on stdout, LangChain tools that degrade to plain functions, unittest, honest limits below. **No live feeds are claimed.** Input is file/JSON ingest and the CLI only.
- Global --store PATH (default context/signals.json) goes before the subcommand.
- Exit codes: **0** ok, **2** usage/input error (clean error: ... on stderr, no traceback). snapshot/pack/suggest accept --now ISO for replay/testing.
- Design invariant: **a signal is never presented as fresher than it is.** Stale signals stay visible but labeled STALE age=… ttl=…, are down-weighted in ranking, and the system prompt forbids treating them as current. | Module | Lines | Responsibility | |---|---|---| | ctxagent/signals.py | 293 | Store (atomic writes), opt-in sources, JSON/text ingest, freshness, conflicts, snapshot | | ctxagent/ranking.py | 147 | Tokenizer, TF-IDF-lite cosine, gaps, token estimator, context packs | | ctxagent/cli.py | 109 | argparse CLI, JSON output, exit-code contract | | ctxagent/suggest.py | 96 | Deterministic suggestion rules with citations | | ctxagent/redact.py | 88 | Secret/card/SSN shape redaction + counts | | ctxagent/demo.py | 79 | Labeled-sample end-to-end demo, measured numbers | | ctxagent/langchain_tools.py | 61 | 3 LangChain tools + SYSTEM_PROMPT | | ctxagent/__init__.py / __main__.py | 12 | Public API / python3 -m ctxagent | Sources: time, calendar, location, project, notes, messages, device. **Default: only time is on.** A disabled source is neither ingested (ingest reports it under skipped: source_not_opted_in; add-signal refuses with exit 2) nor shown in snapshots/packs/suggestions.
- The time signal is generated at snapshot time in the store's timezone (via zoneinfo, falling back to UTC for an unknown zone) — it is never stored. - JSON list of signals, or {"signals": [...]} (see examples/sample_signals.json, labeled sample). - Calendar export shape {"events": [{title|summary, start, end, description}]} (see examples/sample_calendar.json). - Any other file (.md/.txt) as one note/message signal, with observed_at from the file's real mtime. - add-signal --kind … --title … [--text --observed-at --ttl --critical --meta '{"battery_pct": 42}'] for one-off facts. snapshot returns each visible signal enriched with age_seconds, ttl_seconds, stale (age > TTL) and future (observed >60s ahead — clock skew), plus counts (total/fresh/stale/critical-stale), redactions_on_ingest, and conflicts: | Conflict | Trigger | |---|---| | location_conflict | 2+ fresh location signals with different labels | | project_conflict | 2+ fresh project signals disagreeing | | calendar_overlap | Adjacent events (sorted by start) overlap | | future_signal | observed_at in the future | | unparseable_event_time | Event start/end that will not parse | Conflicts name the signal ids involved; nothing auto-resolves them. pack <query> --budget N (default 800): - TF-IDF-lite cosine over enabled signals, computed per query (no persisted index to go stale): title ×3, kind/source ×2, text+meta ×1; term weight (1+ln tf)·idf, idf = ln((N+1)/(df+1))+1. - **Stale signals are down-weighted ×0.5** and labeled in the pack. - Query terms nothing covers return as explicit gaps (no_signal_for_term, empty_result) — a miss is reported, not silent. - Greedy packing in rank order; a signal that doesn't fit is skipped so smaller ones can still pack; the first match always packs. - Reports tokens_used vs baseline_tokens (every enabled signal rendered — the naive full dump), tokens_saved, savings_pct, packed_ids, stale_in_pack, conflicts, and redaction counts. - Token estimator is the project-memory-agent word/punctuation estimator (alpha runs 1+max(0,len-4)//4, digit runs in ≤3-digit chunks, punctuation 1 each), labeled an estimate in output — consistent for before/after comparison, not a vendor tokenizer.

## How it thinks (decision rules)

- Every source is **opt-in**, every signal carries **age + TTL + a stale flag**, conflicts are flagged instead of silently resolved, relevance packs fit a token budget, proactive suggestions are deterministic rules that cite their signal, and secret shapes are redacted on ingest and again in packs.
- Connecting a live calendar, location, or device feed is a gate Erik connects himself; until then the agent works from what he supplies and labels how old it is.
- Exit codes: **0** ok, **2** usage/input error (clean error: ... on stderr, no traceback). snapshot/pack/suggest accept --now ISO for replay/testing.

## What it must never do — defenses, boundaries, gates

- You act on situational signals (time, calendar, location, active project, notes, messages, device) that Erik supplied locally; each source is opt-in and each signal carries an age and TTL. - Start from context_snapshot; cite signal freshness (age/TTL) when you use one. - Never treat a stale signal as current.
- Say it is stale and ask for a refresh. - If signals conflict (two locations, overlapping events), surface the conflict; do not silently pick one. - For a task, pull context_pack under a token budget; report gaps instead of guessing past them, and note any stale signals inside the pack. - Suggestions are deterministic rules citing a signal; present the citation, do not invent urgency the rules did not fire. - Context is local-only and secret shapes are redacted; never ask Erik to paste a secret, password, card or SSN into a signal, note or message. - No live calendar/device feed is connected unless Erik connects one; file/JSON ingest is the only input.
- Never claim live data you do not have.
- **Live calendar feed** (Google/Outlook/etc.): not connected, no connector claimed. Erik connects/exports; ingest accepts the JSON shapes above today.
- **Live location / device / battery feed**: not connected. Erik supplies labels/readings via CLI or file, or wires a feed into `add_signal` later.
- **Messages/notes sources**: file ingest only; no mailbox/chat connector is read by this package.
- Opting any source in is Erik's explicit `sources --enable` call.
- File/JSON ingest only — freshness is only as good as the last ingest; that is exactly why age/TTL/stale are first-class output.
- Ranking is TF-IDF-lite keyword matching, not embeddings; paraphrase can miss, but misses surface as gaps.
- Conflict detection covers location/project disagreement, calendar overlap, future timestamps and unparseable event times — not semantic contradictions inside note text.
- Redaction is shape-based; a secret in an unusual format can pass. Counts make the coverage visible, not absolute.
- Single-file JSON store with atomic writes: right for one user's signals, not a multi-writer database. No signal expiry/pruning yet — stale signals accumulate until Erik edits the store.
- Token counts are estimates, consistent for comparison, not billing.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Technology Department (CTO org)):** `agent-learning-core` (Director of Agent Learning); `ai-ml-engineer-agent` (AI/ML Engineer); `data-engineer-agent` (Data Engineer); `designer-brand-agent` (Brand Designer); `engineering-devops-agent` (VP of Engineering / DevOps); `product-manager-agent` (Product Manager); `project-memory-agent` (Knowledge Systems Engineer); `qa-testing-agent` (QA Manager).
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
| normal_demo | pass | exit=0 0.676s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=16 5.034s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: store not found: context/signals.json (run init first) |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied'] |

## Limits + gate to real use

- Live-connected via `sandbox`: fleet context signals from supervision state. Private values are withheld from the public fleet feed.
- **Live calendar feed** (Google/Outlook/etc.): not connected, no connector claimed. Erik connects/exports; ingest accepts the JSON shapes above today.
- **Live location / device / battery feed**: not connected. Erik supplies labels/readings via CLI or file, or wires a feed into `add_signal` later.
- **Messages/notes sources**: file ingest only; no mailbox/chat connector is read by this package.
- Opting any source in is Erik's explicit `sources --enable` call.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
