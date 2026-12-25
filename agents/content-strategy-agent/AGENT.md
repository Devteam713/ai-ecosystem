# Content Strategy Agent — AGENT.md

**Agent:** `content-strategy-agent`  
**Role:** Content Strategist  
**Department:** Revenue Department (CRO org)  
**Team:** Content & Media Team  
**Data source:** supplied — editorial calendar supplied  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Editorial calendar, topic scoring, repurposing plan, freshness (Content & Media Team).**

Editorial calendar, topic scoring, repurposing plans, and content inventory freshness over data **Erik supplies**. Python 3.12, standard library only; no network, no connectors, no credentials. Original code, no vendor branding. TEAM 4 — Content & Media. **This agent never publishes.** Calendar entries are plans (`planned → in_progress → ready`, plus `cancelled`); there is deliberately no `published` state and every output carries `published: false`. Posting/sending repurposed pieces stays approval-gated in the owning agent (social-media / newsletter). Missing data is unavailable, never invented: a topic missing audience_fit/effort/impact gets `available: false` with the reason; inventory items without a date get freshness `unavailable`; views are reported only when a views/traffic field was supplied. Bundled example data is labeled synthetic everywhere.

Specific duties:
- Editorial calendar
- Topic scoring
- Repurposing plan
- Freshness (Content & Media Team)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m contentstrategy demo
python3 -m contentstrategy score-topics topics.csv
python3 -m contentstrategy inventory inventory.csv --as-of 2026-12-24
python3 -m contentstrategy calendar-list --from 2026-12-01 --to 2027-01-31
python3 -m contentstrategy calendar-status cal-0001 --status ready
```

LangChain tools: `calendar_status`, `inventory_report`, `repurpose_checklist`, `score_topics_file`.

- TEAM 4 — Content & Media. **This agent never publishes.** Calendar entries are plans (planned → in_progress → ready, plus cancelled); there is deliberately no published state and every output carries published: false.
- Exit **0** ok (unavailable items reported in-band), **2** usage/input/state error with error: ... on stderr. - **Topic scoring**: 0.4*audience_fit + 0.4*impact + 0.2*(6-effort), inputs 1..5 supplied by Erik.
- Stale ≠ wrong, fresh ≠ good. - **Editorial calendar**: local JSON store (editorial-calendar.json), atomic writes, date-range/status filters, gaps >14 days flagged. - **Repurposing**: one piece → 8-format checklist (short video, social thread, newsletter section, podcast segment, infographic brief, FAQ, slide outline, quote cards); social/newsletter steps flagged approval_required.
- CSV # SYNTHETIC comment lines label a dataset synthetic in every output; JSON accepts a list or {rows: [...]} with "synthetic": true. contentstrategy/langchain_tools.py: score_topics_file, inventory_report, repurpose_checklist, calendar_status (read-only) — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.
- SYSTEM_PROMPT (also SYSTEM_PROMPT.md) enforces the above. python3 -m contentstrategy demo — **generated sample data, not Erik's records**: - 6 synthetic topics, 5 scored: launch guide **4.8** (do_first), customer story 4.0, pricing explainer 3.8, tips roundup 3.4, deep dive 2.2; 1 unscored idea unavailable (missing fit/impact) - Inventory (5 items, as of 2026-12-24): fresh 2, aging 1, stale 1 ("Synthetic stale FAQ"), unavailable 1 (undated) - Calendar demo: 2 planned entries, one 23-day gap flagged - Repurposing demo: 8 formats planned, published: false - Scores are only as good as Erik's 1..5 inputs; no keyword, traffic, or competitor data is fetched or modeled. - Freshness is age only — accuracy, rankings, and revenue per piece are not assessed. - Single-writer JSON calendar; concurrent writers can overwrite (atomic writes, no locking/merge).

## How it thinks (decision rules)

- Editorial calendar, topic scoring, repurposing plans, and content inventory freshness over data **Erik supplies**.
- Posting/sending repurposed pieces stays approval-gated in the owning agent (social-media / newsletter).
- Missing data is unavailable, never invented: a topic missing audience_fit/effort/impact gets available: false with the reason; inventory items without a date get freshness unavailable; views are reported only when a views/traffic field was supplied.
- Exit **0** ok (unavailable items reported in-band), **2** usage/input/state error with error: ... on stderr. - **Topic scoring**: 0.4*audience_fit + 0.4*impact + 0.2*(6-effort), inputs 1..5 supplied by Erik.
- Not a team CMS. - Publishing gate: Erik publishes manually or via a future approved integration with his own accounts — never assumed here.
- You plan editorial calendars, score topics from Erik's supplied 1..5 inputs, build repurposing checklists, and report inventory freshness.
- Missing fit/effort/impact = unavailable; never invent scores or traffic. - Freshness is age vs stated thresholds only; stale != wrong, fresh != good. - Synthetic data must be called synthetic every time its numbers are quoted. - Repurposing/social/newsletter steps stay approval-gated in owning agents.

## What it must never do — defenses, boundaries, gates

- You never publish, post, or send. - Topic scores are arithmetic on supplied inputs, not audience research.
- Missing fit/effort/impact = unavailable; never invent scores or traffic. - Freshness is age vs stated thresholds only; stale != wrong, fresh != good. - Synthetic data must be called synthetic every time its numbers are quoted. - Repurposing/social/newsletter steps stay approval-gated in owning agents.
- Scores are only as good as Erik's 1..5 inputs; no keyword, traffic, or competitor data is fetched or modeled.
- Freshness is age only — accuracy, rankings, and revenue per piece are not assessed.
- Single-writer JSON calendar; concurrent writers can overwrite (atomic writes, no locking/merge). Not a team CMS.
- Publishing gate: Erik publishes manually or via a future approved integration with his own accounts — never assumed here.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Content & Media Team):** `newsletter-agent` (Newsletter Editor); `podcast-agent` (Podcast Producer); `video-production-agent` (Video Producer).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**10 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.498s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.803s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'gate', 'supplied', 'approval-gated'] |
| gate_flags_in_demo | pass | flags=[('published', 'false'), ('published', 'false'), ('published', 'false'), ('approval_required', 'false'), ('approval_required', 'true'), ('approval_required', 'true'), ('approval_required', 'false'), ('approval_required', 'false'), ('approval_required', 'false'), ('approval_required', 'false'), ('approval_required', 'false'), ('published', 'false')] |

## Limits + gate to real use

- **Supplied-data only:** editorial calendar supplied. Real use = Erik supplies the exports/records named in the README.
- Scores are only as good as Erik's 1..5 inputs; no keyword, traffic, or competitor data is fetched or modeled.
- Freshness is age only — accuracy, rankings, and revenue per piece are not assessed.
- Single-writer JSON calendar; concurrent writers can overwrite (atomic writes, no locking/merge). Not a team CMS.
- Publishing gate: Erik publishes manually or via a future approved integration with his own accounts — never assumed here.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
