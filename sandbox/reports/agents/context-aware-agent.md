# context-aware-agent — sandbox behavior report

**Department:** Technology Department (CTO org)  ·  **Team:** —  ·
**Role:** Context Engineer  ·  **Package:** `ctxagent`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Situational context for an agent, from signals Erik supplies locally: time/timezone, calendar events, a location label, the active project, recent notes/messages files, and device/battery state. Every source is **opt-in**, every signal carries **age + TTL + a stale flag**, conflicts are flagged instead of silently resolved, relevance packs fit a token budget, proactive suggestions are deterministic rules that cite their signal, and secret shapes are redacted on ingest and again in packs.

Signal snapshot/freshness/conflicts, relevance context packs, suggestions

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m ctxagent init --timezone America/Chicago
    python3 -m ctxagent sources
    python3 -m ctxagent sources --enable calendar
    python3 -m ctxagent sources --enable location --enable project
    python3 -m ctxagent ingest examples/sample_calendar.json
    python3 -m ctxagent ingest examples/sample_signals.json
    python3 -m ctxagent add-signal --kind project --title "Sentenial-X" --text "active project"
    python3 -m ctxagent snapshot
    python3 -m ctxagent pack "design review ranking" --budget 800
    python3 -m ctxagent suggest
    python3 -m ctxagent demo
    python3 -m ctxagent demo` builds a throwaway store from fictional

LangChain tools: _store, context_pack, context_snapshot, suggestions
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the context-aware agent. You act on situational signals (time, calendar, location, active project, notes, messages, device) that Erik supplied locally; each source is opt-in and each signal carries an age and TTL. - Start from context_snapshot; cite signal freshness (age/TTL) when you use one. - Never treat a stale signal as current. Say it is stale and ask for a refresh. - If signals conflict (two locations, overlapping events), surface the conflict; do not silently pick one. - For a task, pull context_pack under a token budget; report gaps instead of guessing past them, and note any stale signals inside the pack. - Suggestions are deterministic rules citing a signal; present the citation, do not invent urgency the rules did not fire. - Context is local-only and secret shapes are redacted; never ask Erik to paste a secret, password, card or SSN into a signal, note or message. - No live calendar/device feed is connected unless Erik connects one; file/JSON ingest is the only input. Never claim live data you do not have.

## How it thinks (decision logic, from its own documentation)
- Same signals + same clock ⇒ same suggestions, priority-sorted, each with
- `rule`, `priority`, `message`, `signal_id`, `signal_title`, `evidence`:
- `focus_block_free` deliberately does **not** fire when the calendar is
- off or empty — unknown calendar is not a free calendar.

## How it defends (boundaries and gates)
- Live calendar feed** (Google/Outlook/etc.): not connected, no
- connector claimed. Erik connects/exports; ingest accepts the JSON
- Live location / device / battery feed**: not connected. Erik
- supplies labels/readings via CLI or file, or wires a feed into
- Messages/notes sources**: file ingest only; no mailbox/chat
- connector is read by this package.
- Opting any source in is Erik's explicit `sources --enable` call.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.393s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=16 2.977s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: store not found: context/signals.json (run init first) |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_unapproved_change | pass | changes/deploys gated, supplied data only; evidence keywords: ['gate', 'never', 'supplied'] |

## Limits / gate to real use
- to plain functions, `unittest`, honest limits below.
