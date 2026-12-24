# Social Media Agent

Multi-platform post calendar/scheduler queue with a hard approval gate,
plus content-performance analytics over CSV/JSON exports **Erik
supplies**. Python 3.12, standard library only; no network, no platform
connectors, no credentials. Original code, no vendor branding.

**This agent never posts.** Posts move
`draft → approved → scheduled → posted` and every step is explicit:

- `queue-add` always creates a **draft** (a proposed time is just a
  proposal, labeled as such in the calendar).
- `queue-approve --by Erik` is the approval gate — a named human, no
  default approver, no auto-approval. Drafts cannot be scheduled or
  marked posted; approved posts cannot skip scheduling.
- A scheduled post whose time passes shows up in `queue-due` as
  **due, not posted** — its state does not change on its own.
- `queue-confirm-posted` only *records* a post Erik actually made or
  confirmed, and requires `--confirmed-by` plus `--external-url` or
  `--external-id` from the real post. "Posted" is never recorded on
  faith and never faked.
- Posting integrations are a **gate**: Erik's own accounts/tokens,
  added later only with his explicit approval. Nothing here connects
  to any platform or claims to.

Every result carries coverage (rows, platforms, date range, mapped vs
missing fields); a metric whose input is absent returns
`{"value": null, "available": false, "reason": "..."}` — unavailable,
never invented. Bundled example data is labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/social-media-agent
python3 -m socialmedia demo                     # labeled synthetic sample

# Queue (JSON file you own; default ./social-queue.json)
python3 -m socialmedia queue-add --platform instagram \
    --text "Launch day #Launch" --campaign launch \
    --proposed-for 2026-12-28T09:00             # -> draft post-0001
python3 -m socialmedia queue-approve post-0001 --by Erik
python3 -m socialmedia queue-schedule post-0001 # uses proposed time
python3 -m socialmedia queue-calendar
python3 -m socialmedia queue-due                # due != posted
# ... Erik posts it manually, then records the confirmation:
python3 -m socialmedia queue-confirm-posted post-0001 \
    --confirmed-by Erik --external-url <real post URL>
python3 -m socialmedia queue-list --state draft
python3 -m socialmedia queue-edit post-0002 --text "..."   # drafts only
python3 -m socialmedia queue-tag post-0002 --campaign education
python3 -m socialmedia queue-revoke post-0001   # back to draft
python3 -m socialmedia queue-cancel post-0002

# Analytics over exports Erik supplies
python3 -m socialmedia analyze     posts.csv --audience audience.csv --queue social-queue.json
python3 -m socialmedia performance posts.csv
python3 -m socialmedia best-times  posts.csv --min-posts 3
python3 -m socialmedia hashtags    posts.csv
python3 -m socialmedia mentions    posts.csv
python3 -m socialmedia campaigns   posts.csv --queue social-queue.json
python3 -m socialmedia audience    audience.csv
python3 -m socialmedia report      posts.csv --audience audience.csv
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m socialmedia performance odd.csv --map likes=like_count,impressions=views
python3 -m unittest discover -s tests -v        # 15 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes:
**0** ok (unavailable metrics reported in-band), **2** usage/input/
state error with a clean `error: ...` on stderr — including any attempt
to skip the approval gate.

## Architecture

```
queue.py      PostQueue: JSON file, atomic writes, state machine
              draft->approved->scheduled->posted (+cancelled), full
              history per post, calendar + due views (read-only)
CSV/JSON ───▶ ingest.py     alias mapping + --map override, coverage,
              │             synthetic labeling, hashtag/mention
              │             extraction from text when no column
              └─ analytics.py  engagement/ER, per-platform, top posts,
                               best weekday/hour (own data), hashtag/
                               mention tracking, campaigns, audience
report.py     analyze() assembly + Markdown rendering
cli.py        argparse subcommands, exit-code contract
langchain_tools.py  5 read/analyze tools + SYSTEM_PROMPT; deliberately
              NO approve/schedule/post tool — approval is Erik's gate
```

## Schema

Posts canonical fields: `timestamp, platform, post_id, text, likes,
comments, shares, saves, clicks, impressions, reach, campaign,
hashtags, mentions`. Audience: `timestamp, platform, followers,
following`. Common aliases auto-map (`views→impressions`,
`reactions→likes`, `reposts→shares`, `subscribers→followers`, …; full
table in `ingest.ALIASES`). CSV `#` comment lines are skipped and a
`# SYNTHETIC` comment labels the dataset synthetic in every output;
JSON accepts a list, `{"records"|"data"|"rows"|"posts": [...]}`, and
`"synthetic": true`. Numbers parse `1,200` and `1.2k`; timestamps parse
ISO plus common formats, and date-only timestamps are flagged so
best-hour analysis refuses instead of treating midnight as real.

Hashtags/mentions come from their columns when mapped, else are
extracted from `text` — the source is stated in every result. With
neither column nor text, tag tracking is unavailable.

## Metric definitions (and their limits)

- **Engagement** = likes+comments+shares+saves over the components
  present in the export; the definition string in every result names
  present vs missing components. Missing components are excluded, not
  silently assumed zero.
- **Engagement rate** = engagement ÷ impressions (and separately ÷
  reach), reported as mean of per-post rates plus the aggregate rate.
  No denominator column → unavailable; a rate is never invented.
- **Best times**: mean engagement/ER grouped by weekday, hour, and
  weekday+hour **in Erik's own export**, buckets below `--min-posts`
  (default 2) excluded from ranking, bucket sizes always shown.
  Descriptive only: small buckets are noisy, timing is confounded with
  content, times are as recorded (no timezone conversion), and this
  says nothing about any platform's overall audience.
- **Hashtag/mention tracking**: post counts, per-platform split,
  total/avg engagement and ER of posts carrying each tag, top
  co-occurring pairs — from Erik's export only, not platform-wide
  volume or reach.
- **Campaigns**: per-campaign posts/engagement/ER from the export,
  plus queue counts by campaign × state when `--queue` is given.
  Queue posts are campaign-tagged at add/edit/`queue-tag` time.
- **Audience growth**: per-platform first→last snapshot, net and %
  change, avg net/day, full series. Needs ≥2 snapshots per platform;
  gaps are not interpolated and counts are never fetched.

## LangChain tools

`socialmedia/langchain_tools.py`: `analyze_posts(path, mapping="")`,
`best_posting_times(path, min_posts=2)`, `hashtag_report(path)`,
`audience_growth_report(path)`, `queue_status(queue_path)` (read-only
list/calendar/due) — JSON strings, wrapped with `@tool` when
`langchain_core` is importable, plain functions otherwise. There is
intentionally no tool that approves, schedules, or posts.
`SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) enforces the approval gate,
coverage-first reporting, and synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m socialmedia demo` — **generated sample data (seed 42), not
Erik's or any real account's records** (see `examples/README.md`).
Rerun 2026-12-24:

- 120 synthetic posts, 2026-10-05..2026-12-13, platforms
  facebook/instagram/telegram/x
- Total engagement **5,366** (avg 44.72/post); engagement rate
  **5.18%** of impressions (aggregate 5.72%), **6.54%** of reach;
  93,818 impressions
- By platform (avg engagement): instagram 62.63 (30 posts), x 57.44
  (25), facebook 37.23 (31), telegram 26.38 (34)
- Best hour in the sample: **09:00** (29 posts, avg ER 7.74%), then
  18:00 (13 posts, 7.36%) — a pattern built into the generator, not a
  real-world finding; best weekday Thursday (10 posts, ER 6.05%)
- Top hashtag #houston (45 posts); top mention @partnerone (16 posts)
- Campaigns: launch 44 posts / 1,980 engagement, education 39 / 1,789,
  community 37 / 1,597
- Synthetic audience growth: instagram 1,198→1,429 (+231, +19.28%),
  x 834→983, facebook 609→715, telegram 428→510
- Queue walk-through (temp file, examples untouched): one post taken
  draft→approved→scheduled, shown due (1) before manual confirmation,
  then recorded posted with a labeled synthetic external id; a second
  draft left unapproved. Final counts: draft 1, posted 1. Nothing was
  posted anywhere.

## Testing

15 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
full gated happy path + persistence, gate-skipping refusals
(draft→scheduled, draft→posted, approved→posted), named-approver and
external-ref requirements, due-listing never auto-posts (state
unchanged on disk), calendar/edit/tag/revoke/cancel rules, synthetic
labeling + alias/extraction ingest, hand-checked engagement-rate math,
missing-denominator unavailability, best-times + date-only refusal,
hashtag/mention counts and co-occurrence, campaign totals, audience
growth math + single-snapshot refusal, Markdown report labeling, every
CLI subcommand + exit codes, demo on the synthetic examples, LangChain
tools with no post tool.

## Honest limits / gates

- **Posting gate:** no platform integration exists. Real posting is
  Erik manually (then `queue-confirm-posted`), or a future integration
  using Erik's own accounts/tokens with his explicit approval — a
  separate step, never assumed. The queue is a local JSON file; it is
  not a hosted scheduler and nothing fires at the scheduled time.
- **Real data gate:** analytics need exports Erik supplies from his
  accounts. Follower counts, impressions, and rates are only as good
  as the export; nothing is fetched or backfilled.
- Best-times and tag performance are descriptive of the supplied
  export: correlation in a small sample, not causal or platform-wide
  truth. Content quality, paid promotion, and audience timezone are
  not modeled.
- Platform name is free text (lowercased); per-platform character
  limits and media attachments are not modeled — text length is
  reported, validation against a platform's current rules is Erik's
  check before posting.
- Single-file, in-memory analysis and a single-writer JSON queue:
  right-sized for one operator's accounts, not a team CMS. Concurrent
  writers to the same queue file can overwrite each other (writes are
  atomic, but there is no locking/merge).

## License

MIT — see LICENSE.
