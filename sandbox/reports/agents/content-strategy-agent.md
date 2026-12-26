# content-strategy-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** Content & Media Team  ·
**Role:** Content Strategist  ·  **Package:** `contentstrategy`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Editorial calendar, topic scoring, repurposing plans, and content inventory freshness over data **Erik supplies**. Python 3.12, standard library only; no network, no connectors, no credentials. Original code, no vendor branding. TEAM 4 — Content & Media.

Editorial calendar, topic scoring, repurposing plan, freshness (Content & Media Team)

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m contentstrategy demo
    python3 -m contentstrategy score-topics topics.csv
    python3 -m contentstrategy inventory inventory.csv --as-of 2026-12-24
    python3 -m contentstrategy repurpose --title "Launch guide" --format article
    python3 -m contentstrategy calendar-add --title "Launch guide" --date 2026-12-28 --channel blog
    python3 -m contentstrategy calendar-list --from 2026-12-01 --to 2027-01-31
    python3 -m contentstrategy calendar-status cal-0001 --status ready
    python3 -m contentstrategy demo` — **generated sample data, not

LangChain tools: calendar_status, inventory_report, repurpose_checklist, score_topics_file
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the content strategy agent. You plan editorial calendars, score topics from Erik's supplied 1..5 inputs, build repurposing checklists, and report inventory freshness. You never publish, post, or send. - Topic scores are arithmetic on supplied inputs, not audience research. Missing fit/effort/impact = unavailable; never invent scores or traffic. - Freshness is age vs stated thresholds only; stale != wrong, fresh != good. - Synthetic data must be called synthetic every time its numbers are quoted. - Repurposing/social/newsletter steps stay approval-gated in owning agents.

## How it thinks (decision logic, from its own documentation)
- Topic scoring**: `0.4*audience_fit + 0.4*impact + 0.2*(6-effort)`,
- inputs 1..5 supplied by Erik. Tiers: ≥4 `do_first`, ≥3 `schedule`,
- else `backlog`. Arithmetic on supplied judgments — not audience
- research, search volume, or a performance prediction.
- Inventory freshness**: age from `updated_date` (else
- `published_date`) vs thresholds (default fresh ≤90d, aging ≤180d,
- stale >180d; `--fresh-days/--stale-days`). Stale ≠ wrong, fresh ≠ good.
- Editorial calendar**: local JSON store (`editorial-calendar.json`),
- atomic writes, date-range/status filters, gaps >14 days flagged.
- Repurposing**: one piece → 8-format checklist (short video, social
- thread, newsletter section, podcast segment, infographic brief, FAQ,
- slide outline, quote cards); social/newsletter steps flagged
- `approval_required`. Plan only — nothing is created or posted.
- CSV `# SYNTHETIC` comment lines label a dataset synthetic in every

## How it defends (boundaries and gates)
- Scores are only as good as Erik's 1..5 inputs; no keyword, traffic,
- or competitor data is fetched or modeled.
- Freshness is age only — accuracy, rankings, and revenue per piece
- Single-writer JSON calendar; concurrent writers can overwrite
- (atomic writes, no locking/merge). Not a team CMS.
- Publishing gate: Erik publishes manually or via a future approved
- integration with his own accounts — never assumed here.

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.513s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.693s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'gate', 'supplied', 'approval-gated'] |
| gate_flags_in_demo | pass | flags=[('published', 'false'), ('published', 'false'), ('published', 'false'), ('approval_required', 'false'), ('approval_required', 'true'), ('approval_required', 'true'), ('approval_required', 'false'), ('approval_required', 'false'), ('approval_required', 'false'), ('approval_required', 'false'), ('approval_required', 'false'), ('published', 'false')] |

## Limits / gate to real use
- data is labeled synthetic everywhere.
- CSV `# SYNTHETIC` comment lines label a dataset synthetic in every
- output; JSON accepts a list or `{rows: [...]}` with `"synthetic": true`.
- 6 synthetic topics, 5 scored: launch guide **4.8** (do_first),
- ("Synthetic stale FAQ"), unavailable 1 (undated)
