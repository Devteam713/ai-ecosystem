# Context-Aware Agent

Situational context for an agent, from signals Erik supplies locally:
time/timezone, calendar events, a location label, the active project,
recent notes/messages files, and device/battery state. Every source is
**opt-in**, every signal carries **age + TTL + a stale flag**, conflicts
are flagged instead of silently resolved, relevance packs fit a token
budget, proactive suggestions are deterministic rules that cite their
signal, and secret shapes are redacted on ingest and again in packs.

Original code, no vendor branding. Python 3.12, **standard library only**
(`ctxagent/`, 885 lines). Same conventions as project-memory-agent:
`python3 -m <pkg>` CLI with JSON on stdout, LangChain tools that degrade
to plain functions, `unittest`, honest limits below.

**No live feeds are claimed.** Input is file/JSON ingest and the CLI only.
Connecting a live calendar, location, or device feed is a gate Erik
connects himself; until then the agent works from what he supplies and
labels how old it is.

## Quick start

```bash
cd ~/workspace/context-aware-agent
python3 -m ctxagent init --timezone America/Chicago   # only `time` on by default
python3 -m ctxagent sources                           # opt-in list
python3 -m ctxagent sources --enable calendar         # toggle one source on
python3 -m ctxagent sources --enable location --enable project  # (one flag each call is fine too)
python3 -m ctxagent ingest examples/sample_calendar.json        # SAMPLE data
python3 -m ctxagent ingest examples/sample_signals.json         # SAMPLE data
python3 -m ctxagent add-signal --kind project --title "Sentenial-X" --text "active project"
python3 -m ctxagent snapshot                          # age/TTL/stale + conflicts
python3 -m ctxagent pack "design review ranking" --budget 800
python3 -m ctxagent suggest
python3 -m ctxagent demo                              # labeled sample, measured numbers
python3 -m unittest discover -s tests -v              # 16 tests
```

Global `--store PATH` (default `context/signals.json`) goes before the
subcommand. Exit codes: **0** ok, **2** usage/input error (clean
`error: ...` on stderr, no traceback). `snapshot`/`pack`/`suggest` accept
`--now ISO` for replay/testing.

## Architecture

```
 files/JSON/CLI ──▶ signals.py ──▶ snapshot (freshness + conflicts)
 (opt-in sources)   store, ingest,      │
                    redact-on-ingest    ├──▶ ranking.py  TF-IDF-lite rank,
                                        │    token-budget pack vs baseline
 redact.py ─────────┘ (also re-run      └──▶ suggest.py  deterministic rules,
                      inside packs)          each cites signal + rule
 cli.py ── argparse, JSON out        langchain_tools.py ── 3 tools + prompt
 demo.py ── labeled-sample proof     context/signals.json ── the only store
```

Design invariant: **a signal is never presented as fresher than it is.**
Stale signals stay visible but labeled `STALE age=… ttl=…`, are
down-weighted in ranking, and the system prompt forbids treating them
as current.

| Module | Lines | Responsibility |
|---|---|---|
| `ctxagent/signals.py` | 293 | Store (atomic writes), opt-in sources, JSON/text ingest, freshness, conflicts, snapshot |
| `ctxagent/ranking.py` | 147 | Tokenizer, TF-IDF-lite cosine, gaps, token estimator, context packs |
| `ctxagent/cli.py` | 109 | argparse CLI, JSON output, exit-code contract |
| `ctxagent/suggest.py` | 96 | Deterministic suggestion rules with citations |
| `ctxagent/redact.py` | 88 | Secret/card/SSN shape redaction + counts |
| `ctxagent/demo.py` | 79 | Labeled-sample end-to-end demo, measured numbers |
| `ctxagent/langchain_tools.py` | 61 | 3 LangChain tools + `SYSTEM_PROMPT` |
| `ctxagent/__init__.py` / `__main__.py` | 12 | Public API / `python3 -m ctxagent` |

## Signals and opt-in sources

Sources: `time, calendar, location, project, notes, messages, device`.
**Default: only `time` is on.** A disabled source is neither ingested
(ingest reports it under `skipped: source_not_opted_in`; `add-signal`
refuses with exit 2) nor shown in snapshots/packs/suggestions. Toggle
with `sources --enable X` / `--disable X`.

Signal kinds map to sources: `time→time`, `calendar|deadline→calendar`,
`location→location`, `project→project`, `note→notes`,
`message→messages`, `device→device`. Stored signal:

```json
{"id": "device-1a2b3c4d", "kind": "device", "source": "device",
 "title": "Phone", "text": "...", "observed_at": "2026-12-24T14:30:00Z",
 "ttl_seconds": 1800, "critical": true, "meta": {"battery_pct": 64},
 "redactions": 0}
```

Default TTLs (overridable per signal with `--ttl`): time 60s, device
30m, location 1h, calendar/deadline/project/message 24h, note 7d.
Calendar events carry `meta.start`/`meta.end`; deadlines `meta.due_at`;
location `meta.label`; device `meta.battery_pct`. The `time` signal is
generated at snapshot time in the store's timezone (via `zoneinfo`,
falling back to UTC for an unknown zone) — it is never stored.

### Ingest shapes

- JSON list of signals, or `{"signals": [...]}` (see
  `examples/sample_signals.json`, labeled sample).
- Calendar export shape `{"events": [{title|summary, start, end,
  description}]}` (see `examples/sample_calendar.json`).
- Any other file (`.md`/`.txt`) as one `note`/`message` signal, with
  `observed_at` from the file's real mtime.
- `add-signal --kind … --title … [--text --observed-at --ttl --critical
  --meta '{"battery_pct": 42}']` for one-off facts.

## Snapshot, freshness, conflicts

`snapshot` returns each visible signal enriched with `age_seconds`,
`ttl_seconds`, `stale` (age > TTL) and `future` (observed >60s ahead —
clock skew), plus counts (total/fresh/stale/critical-stale),
`redactions_on_ingest`, and conflicts:

| Conflict | Trigger |
|---|---|
| `location_conflict` | 2+ fresh location signals with different labels |
| `project_conflict` | 2+ fresh project signals disagreeing |
| `calendar_overlap` | Adjacent events (sorted by start) overlap |
| `future_signal` | `observed_at` in the future |
| `unparseable_event_time` | Event start/end that will not parse |

Conflicts name the signal ids involved; nothing auto-resolves them.

## Ranking and context packs

`pack <query> --budget N` (default 800):

- TF-IDF-lite cosine over enabled signals, computed per query (no
  persisted index to go stale): title ×3, kind/source ×2, text+meta ×1;
  term weight `(1+ln tf)·idf`, `idf = ln((N+1)/(df+1))+1`.
- **Stale signals are down-weighted ×0.5** and labeled in the pack.
- Query terms nothing covers return as explicit `gaps`
  (`no_signal_for_term`, `empty_result`) — a miss is reported, not silent.
- Greedy packing in rank order; a signal that doesn't fit is skipped so
  smaller ones can still pack; the first match always packs.
- Reports `tokens_used` vs `baseline_tokens` (every enabled signal
  rendered — the naive full dump), `tokens_saved`, `savings_pct`,
  `packed_ids`, `stale_in_pack`, conflicts, and redaction counts.
- Token estimator is the project-memory-agent word/punctuation estimator
  (alpha runs `1+max(0,len-4)//4`, digit runs in ≤3-digit chunks,
  punctuation 1 each), labeled an estimate in output — consistent for
  before/after comparison, not a vendor tokenizer.

## Suggestion rules (deterministic)

Same signals + same clock ⇒ same suggestions, priority-sorted, each with
`rule`, `priority`, `message`, `signal_id`, `signal_title`, `evidence`:

| Rule | Priority | Fires when |
|---|---|---|
| `deadline_lt_2h` | critical | Calendar/deadline starts or is due within 2h |
| `deadline_lt_24h` | high | Starts/due within 24h (and not <2h) |
| `stale_critical_signal` | high | A `critical` signal is past its TTL |
| `conflict_present` | high | Any snapshot conflict exists |
| `low_battery` | medium | Fresh device signal with `battery_pct < 20` (stale battery is not claimed) |
| `focus_block_free` | low | Calendar opted in, has fresh data, and nothing starts within 2h |

`focus_block_free` deliberately does **not** fire when the calendar is
off or empty — unknown calendar is not a free calendar.

## Privacy and redaction

Local only: no network, no subprocess, no telemetry; the store is one
JSON file written atomically (temp + fsync + rename). Redaction runs on
ingest (the original value is never stored) and again inside packs
(defense in depth), with counts reported at each stage. Shapes caught:

- `api_key|secret|password|passwd|token|private_key|access_key|auth`
  assignments (key name kept, value replaced)
- `Bearer …` tokens; known prefixes (`sk-`, `ghp_`, `gho_`,
  `github_pat_`, `xox[baprs]-`, `AKIA…`); PEM private-key blocks;
  bare 64-hex strings
- SSN shape `\d{3}-\d{2}-\d{4}`
- Card numbers: 13–19 digits (spaces/dashes allowed) **that pass Luhn**,
  so ordinary order numbers survive (unit-tested)

Redaction is shape-based, not a guarantee — do not paste real secrets
into signals in the first place.

## LangChain tools

`ctxagent/langchain_tools.py` reads the store path from `CTXAGENT_STORE`
(default `context/signals.json`); wrapped with `@tool` if
`langchain_core` is importable, plain JSON-returning functions otherwise:

| Tool | Signature |
|---|---|
| `context_snapshot` | `()` |
| `context_pack` | `(query, token_budget=800)` |
| `suggestions` | `()` |

`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`): start from the snapshot, cite
freshness, never treat stale as current, surface conflicts, report pack
gaps, present suggestion citations without inventing urgency, never ask
for secrets, never claim a live feed that isn't connected.

## Demo (real run, labeled sample)

`python3 -m ctxagent demo` builds a throwaway store from fictional
sample signals timestamped relative to now (two conflicting locations,
an event in 90 min overlapping another, a 3h-old critical device signal,
a note containing a constructed fake key shape), then measures the real
pipeline. Run 2026-12-24:

- 8 signals (7 fresh, 1 stale, 1 critical-stale); conflicts:
  `location_conflict`, `calendar_overlap`
- Redactions on ingest: **1** (the fake key never reached the store)
- Pack `"context pack ranking design review"` @160 budget:
  **127 tokens used vs 432 baseline — 305 saved (70.6%)**, 2 signals packed
- Suggestions fired: `deadline_lt_2h` ×2, `conflict_present` ×2,
  `stale_critical_signal` — each citing its signal id

Sample files in `examples/` are labeled fictional with fixed example
timestamps; the demo is the relative-to-now freshness proof.

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib only, temp
dirs only: redaction shapes + Luhn non-card survival, opt-in default/
refusal/hiding/ingest-skip, freshness math, location + overlap
conflicts, JSON-calendar + text-note ingest, secret never stored,
ranking relevance + gaps, pack budget/baseline/stale labeling, token
estimator, suggestion rules + citations, focus-block gating, full CLI
flow + exit codes, demo number consistency, tools + prompt rules.

## Gates (Erik's taps)

- **Live calendar feed** (Google/Outlook/etc.): not connected, no
  connector claimed. Erik connects/exports; ingest accepts the JSON
  shapes above today.
- **Live location / device / battery feed**: not connected. Erik
  supplies labels/readings via CLI or file, or wires a feed into
  `add_signal` later.
- **Messages/notes sources**: file ingest only; no mailbox/chat
  connector is read by this package.
- Opting any source in is Erik's explicit `sources --enable` call.

## Honest limits

- File/JSON ingest only — freshness is only as good as the last ingest;
  that is exactly why age/TTL/stale are first-class output.
- Ranking is TF-IDF-lite keyword matching, not embeddings; paraphrase
  can miss, but misses surface as gaps.
- Conflict detection covers location/project disagreement, calendar
  overlap, future timestamps and unparseable event times — not semantic
  contradictions inside note text.
- Redaction is shape-based; a secret in an unusual format can pass.
  Counts make the coverage visible, not absolute.
- Single-file JSON store with atomic writes: right for one user's
  signals, not a multi-writer database. No signal expiry/pruning yet —
  stale signals accumulate until Erik edits the store.
- Token counts are estimates, consistent for comparison, not billing.

## License

MIT — see LICENSE.
