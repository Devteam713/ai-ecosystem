# Traffic Agent

**Web traffic analytics** over logs **you supply** as CSV/JSON (server
logs, analytics exports, hit/event dumps): sessions, sources/mediums,
pages, bounce, conversion, UTM parsing + first/last-touch campaign
attribution, hourly/daily patterns, anomaly spikes/drops, bot-filter
heuristics, top pages/referrers and ordered funnels — with coverage
reported first and every missing field marked **unavailable**, never
invented. Python 3.12, standard library only; no database, no
connectors, no network. Original code, no vendor branding.

> **Road traffic is a connector gate, not a feature here.** This agent
> has no live feed of any kind — no current visitors, no real-time
> anything, and no vehicle/road conditions. Live road traffic would
> need a separate, explicitly-approved connector to a traffic data
> provider (with its own credentials/terms); it is not built and no
> live traffic data is faked anywhere in this repo.

The gate to real numbers is explicit: **Erik supplies a CSV/JSON log
export** and this computes on it. Nothing here connects to an analytics
platform or claims to; the bundled example data is labeled synthetic
everywhere it appears.

## Quick start

```bash
cd ~/workspace/traffic-agent
python3 -m traffic demo                                          # labeled synthetic sample
python3 -m traffic analyze     path/to/log.csv                   # everything, JSON
python3 -m traffic metrics     path/to/log.csv                   # sessions/bounce/conversion
python3 -m traffic sources     path/to/log.csv --top 10
python3 -m traffic pages       path/to/log.csv
python3 -m traffic attribution path/to/log.csv                   # first vs last touch
python3 -m traffic patterns    path/to/log.csv                   # hourly/weekday/daily
python3 -m traffic anomalies   path/to/log.csv                   # daily spikes/drops
python3 -m traffic bots        path/to/log.csv                   # heuristic report
python3 -m traffic funnel      path/to/log.csv --steps /,/pricing,/signup
python3 -m traffic analyze     path/to/log.csv --exclude-bots    # drop flagged hits first
python3 -m traffic report      path/to/log.csv                   # Markdown
python3 -m traffic report      path/to/log.csv --format json --out report.json
# Odd headers? Map them explicitly (canonical=your_column):
python3 -m traffic metrics odd.csv --map timestamp=when,page=where,visitor_id=uid
python3 -m unittest discover -s tests -v                         # 16 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable metrics are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr.

## Architecture

```
CSV/JSON log ─▶ ingest.py      schema mapping (aliases + --map override),
                               typed parsing, UTM extraction, coverage
                ├─ metrics.py      sessions, bounce, conversion,
                │                  source/medium/campaign + page breakdowns
                ├─ attribution.py  first-touch vs last-touch credit
                ├─ patterns.py     hourly / weekday / daily
                ├─ anomalies.py    daily spikes/drops (z-score + IQR)
                ├─ bots.py         UA-token / missing-UA / burst heuristics
                ├─ funnel.py       ordered steps you name (never inferred)
                └─ report.py       analyze() assembly + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  5 tools over the same modules (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
```

Design invariant: **coverage before conclusions.** Every result carries
which canonical fields were mapped, which are missing, parse-error
counts and the timestamp range. A metric whose inputs are absent
returns `{"value": null, "available": false, "reason": "..."}` — the
agent is instructed (SYSTEM_PROMPT.md) to quote that reason, not fill
the gap.

## Schema mapping

Canonical fields: `timestamp, session_id, visitor_id, page, url,
referrer, source, medium, campaign, event, converted, duration_seconds,
user_agent, status_code, device`. Auto-detection matches common aliases
in priority order (`page_path/path/uri` → `page`; `referer/http_referer`
→ `referrer`; `utm_source` → `source`; `event_name/stage` → `event`;
full table in `ingest.ALIASES`). Headers are normalized
(case/space/hyphen-insensitive), CSV comment lines starting with `#`
are skipped (a `# SYNTHETIC` comment labels the dataset as sample data
in every output), delimiters are sniffed, timestamps parse ISO plus
common formats and epoch seconds/ms. JSON accepts a list of objects or
`{"records"|"data"|"rows"|"hits"|"events": [...]}`.
`--map field=column,...` overrides detection; unknown fields/columns
are clean errors naming the actual columns.

**UTM parsing:** `utm_source/medium/campaign/term/content` are parsed
out of `url` (or a full-URL `page`) and fill source/medium/campaign
when those columns are absent/empty. Page paths are derived from URLs
when `page` is missing.

## Metric definitions (and their limits)

| Metric | Definition | Needs |
|---|---|---|
| pageviews/hits | row count (one row = one hit; mixed event logs count all rows, stated) | — |
| unique_visitors | distinct `visitor_id` | visitor_id |
| sessions | explicit `session_id` groups; else **derived** visitor + 30-min inactivity gap (labeled); else unavailable | session_id, or visitor_id+timestamp |
| pages_per_session | hits in sessions / sessions | sessions |
| bounce_rate_pct | single-hit sessions / sessions (definition stated; one page ≠ bad visit) | sessions |
| avg_session_duration_seconds | last−first hit timestamp, multi-hit sessions only (overstates typical, stated) | sessions+timestamp |
| conversion_rate_pct | sessions with a conversion / sessions. Basis: explicit `converted` flag, else known conversion event names (`purchase, signup, …`); neither → unavailable, never inferred from page names | converted or event |
| sources/mediums/campaigns | per-segment sessions, share, bounce, conversion; source = explicit/UTM → referrer domain → `(direct)`, medium = explicit/UTM → `referral`/`(none)`; attributed to the session's first hit | sessions |
| top/landing/exit pages, top referrers | hit counts; landing = first page of session, exit = last; referrers by domain | page/url (+sessions for landing/exit) |

## Attribution, patterns, anomalies, bots, funnel

- **Attribution**: unit is the visitor when `visitor_id` exists, else
  the session. Converting units are credited to the source/medium/
  campaign of their **first** session (first-touch) and of the session
  they converted in (last-touch). Caveat baked into output: first =
  first *in this log window* (left-censored); credit is bookkeeping,
  not proof the touch caused the conversion.
- **Patterns**: hits by hour (0–23), weekday and date, plus peak hour.
  Hours are **as logged** — the source's timezone, never converted.
- **Anomalies**: z-score (|z| ≥ 2.5 default, `--z-threshold`) **and**
  IQR fences (1.5×IQR) on daily hit counts; zero-hit dates inside the
  range count as 0 (stated); each flag lists direction (spike/drop)
  and which method(s) caught it. Needs ≥4 days. A spike is a prompt to
  check campaigns, outages, bot bursts and tracking breaks — not proof
  of any of them.
- **Bot heuristics — labeled, not proof**: known bot/crawler/tool
  tokens in the user-agent (`bot, crawler, headless, curl/,
  python-requests, …`), missing user-agent (only when the column
  exists; otherwise that signal is stated unavailable), and request
  bursts (≥30 hits/minute from one visitor/session). `--exclude-bots`
  recomputes any analysis without flagged hits; compare both — the
  filter itself can be wrong (shared agents, well-behaved crawlers).
- **Funnel**: ordered steps **you name** (`--steps /,/pricing,/signup`,
  pages or event names); a session reaches step k only by hitting
  steps 1..k in order (subsequence; detours/repeats fine). No steps →
  unavailable; steps are never inferred from page names.

## LangChain tools

`traffic/langchain_tools.py`: `analyze_dataset(path, mapping="",
funnel_steps="")`, `traffic_metrics(path, mapping="", exclude_bots=False)`,
`campaign_attribution(path, mapping="")`, `detect_anomalies(path,
mapping="")`, `traffic_funnel(path, steps, mapping="")` — JSON strings,
wrapped with `@tool` when `langchain_core` is importable, plain
functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) forbids
claiming any live/road traffic, requires citing coverage and missing
fields, session/conversion bases, bot-heuristic labeling, and calling
synthetic data synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m traffic demo` runs the full pipeline on
`examples/synthetic_traffic.csv` — **generated sample data (seed 7),
not Erik's or any real site's traffic** (see `examples/README.md`).
Rerun 2026-12-24:

- 1,875 hits, 2026-05-04..2026-05-24, 13/15 canonical fields mapped
  (`duration_seconds`, `status_code` missing)
- 900 sessions (explicit `session_id`), 357 unique visitors,
  2.08 pages/session, bounce **28.44%**, avg session duration 136.3s
  (multi-hit sessions only)
- Conversion **8.89%** (80/900 converting sessions); excluding
  heuristic-flagged bots: 866 sessions, conversion 8.55%
- Top source/medium google / organic 276 sessions (30.67%, conversion
  11.59%); (direct) / (none) 189; google / cpc 160
- Top pages `/` 900 (48.0%), `/pricing` 280, `/blog/seo-tips` 214;
  top referrer www.google.com (436 hits)
- Attribution: 74 converting visitors; first-touch google / organic
  35 (47.3%) vs last-touch 29 (39.19%) — sample-data artifacts, quoted
  only to show the math runs
- Peak hour 11:00 as logged (162 hits, 8.64%)
- Anomalies: spike 2026-05-17 (464 hits, z=4.355, both methods — the
  deliberate spike); drop 2026-05-21 (10 hits, IQR — the deliberate
  drop); mean 89.29 hits/day over 21 days
- Bots: 79/1,875 hits flagged (4.21%), all by UA token
- Funnel `/` 900 → `/pricing` 280 (31.11%) → `/signup` 166 (59.29%) →
  `/thank-you` 80 (48.19%); overall **8.89%**

## Testing

16 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
CSV/JSON ingest + alias headers + synthetic labeling, UTM parsing/fill,
`--map` override and its errors, session/bounce/conversion math on a
hand-checked fixture, derived 30-minute-gap sessions labeled,
missing-field unavailability (never invented), source/page/referrer
breakdowns, first-vs-last-touch attribution, hourly/weekday/daily
patterns, anomaly spike+drop + small-n refusal, bot heuristics +
exclusion + missing-UA-column honesty, ordered funnel + no-steps
refusal + out-of-order non-counting, Markdown/JSON report, every CLI
subcommand + exit codes, demo on the synthetic example (spike/drop
flagged, funnel overall == conversion rate), LangChain tools as plain
functions.

## Honest limits / gates

- **Road/live traffic gate:** no live feed exists here. Road/vehicle
  traffic, real-time visitors, or streaming hits each need a separate,
  explicitly-approved connector with its own credentials/terms. Until
  then this agent only analyzes log files Erik supplies — it will not
  fake current conditions.
- **Real data gate:** Erik supplies the export. No analytics-platform
  connectors are built or claimed.
- Identity is whatever the log says: visitor/session IDs, cookie
  churn, cross-device stitching and consent-mode gaps are the source
  system's problem, reported as-is. Derived sessions (30-min gap) are
  an approximation and labeled as such.
- Bot filtering is heuristic: it will miss polite scrapers with browser
  user-agents and can flag legitimate automation. Treat flagged share
  as a range to investigate, not ground truth.
- Attribution is first/last-touch bookkeeping over the log window —
  no multi-touch model, no incrementality, no causal claim.
- Timestamps are taken as logged (no timezone conversion); a log mixing
  timezones will smear hourly patterns.
- Single-file, in-memory analysis: right-sized for exports up to
  roughly hundreds of thousands of rows, not a warehouse.

## License

MIT — see LICENSE.
