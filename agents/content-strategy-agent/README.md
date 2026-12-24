# Content Strategy Agent

Editorial calendar, topic scoring, repurposing plans, and content
inventory freshness over data **Erik supplies**. Python 3.12, standard
library only; no network, no connectors, no credentials. Original code,
no vendor branding. TEAM 4 — Content & Media.

**This agent never publishes.** Calendar entries are plans
(`planned → in_progress → ready`, plus `cancelled`); there is
deliberately no `published` state and every output carries
`published: false`. Posting/sending repurposed pieces stays
approval-gated in the owning agent (social-media / newsletter).

Missing data is unavailable, never invented: a topic missing
audience_fit/effort/impact gets `available: false` with the reason;
inventory items without a date get freshness `unavailable`; views are
reported only when a views/traffic field was supplied. Bundled example
data is labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/content-strategy-agent
python3 -m contentstrategy demo
python3 -m contentstrategy score-topics topics.csv
python3 -m contentstrategy inventory inventory.csv --as-of 2026-12-24
python3 -m contentstrategy repurpose --title "Launch guide" --format article
python3 -m contentstrategy calendar-add --title "Launch guide" --date 2026-12-28 --channel blog
python3 -m contentstrategy calendar-list --from 2026-12-01 --to 2027-01-31
python3 -m contentstrategy calendar-status cal-0001 --status ready
python3 -m unittest discover -s tests -v   # 11 tests
```

JSON on stdout. Exit **0** ok (unavailable items reported in-band),
**2** usage/input/state error with `error: ...` on stderr.

## How it works

- **Topic scoring**: `0.4*audience_fit + 0.4*impact + 0.2*(6-effort)`,
  inputs 1..5 supplied by Erik. Tiers: ≥4 `do_first`, ≥3 `schedule`,
  else `backlog`. Arithmetic on supplied judgments — not audience
  research, search volume, or a performance prediction.
- **Inventory freshness**: age from `updated_date` (else
  `published_date`) vs thresholds (default fresh ≤90d, aging ≤180d,
  stale >180d; `--fresh-days/--stale-days`). Stale ≠ wrong, fresh ≠ good.
- **Editorial calendar**: local JSON store (`editorial-calendar.json`),
  atomic writes, date-range/status filters, gaps >14 days flagged.
- **Repurposing**: one piece → 8-format checklist (short video, social
  thread, newsletter section, podcast segment, infographic brief, FAQ,
  slide outline, quote cards); social/newsletter steps flagged
  `approval_required`. Plan only — nothing is created or posted.

CSV `# SYNTHETIC` comment lines label a dataset synthetic in every
output; JSON accepts a list or `{rows: [...]}` with `"synthetic": true`.

## LangChain tools

`contentstrategy/langchain_tools.py`: `score_topics_file`,
`inventory_report`, `repurpose_checklist`, `calendar_status`
(read-only) — JSON strings, `@tool`-wrapped when `langchain_core` is
importable, plain functions otherwise. No publish/post tool exists.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) enforces the above.

## Demo (real run on labeled synthetic data, 2026-12-24)

`python3 -m contentstrategy demo` — **generated sample data, not
Erik's records**:

- 6 synthetic topics, 5 scored: launch guide **4.8** (do_first),
  customer story 4.0, pricing explainer 3.8, tips roundup 3.4,
  deep dive 2.2; 1 unscored idea unavailable (missing fit/impact)
- Inventory (5 items, as of 2026-12-24): fresh 2, aging 1, stale 1
  ("Synthetic stale FAQ"), unavailable 1 (undated)
- Calendar demo: 2 planned entries, one 23-day gap flagged
- Repurposing demo: 8 formats planned, `published: false`

## Honest limits / gates

- Scores are only as good as Erik's 1..5 inputs; no keyword, traffic,
  or competitor data is fetched or modeled.
- Freshness is age only — accuracy, rankings, and revenue per piece
  are not assessed.
- Single-writer JSON calendar; concurrent writers can overwrite
  (atomic writes, no locking/merge). Not a team CMS.
- Publishing gate: Erik publishes manually or via a future approved
  integration with his own accounts — never assumed here.

## License

MIT — see LICENSE.
