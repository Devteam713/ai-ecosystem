# SEO Agent — AGENT.md

**Agent:** `seo-agent`  
**Role:** SEO Manager  
**Department:** Revenue Department (CRO org)  
**Team:** Growth Team  
**Data source:** supplied — supplied keyword/rank data; no crawling  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Keyword register, page-audit checklist, rank-tracking import/movement, internal-link inventory — supplied data only, no live crawling (Growth Team).**

Keyword register, page-audit checklist, rank-tracking import/movement and internal-link inventory — over data **you supply** (CSV/JSON exports and saved HTML files). Python 3.12, standard library only. **No live crawling**: there is no fetch feature at all, and nothing here claims live rankings, traffic, backlinks or indexation. Missing data is **unavailable**, never estimated. Original code, no vendor branding. The gate to real numbers is explicit: **Erik supplies the exports / saved HTML** (from Search Console, a rank tracker, a spreadsheet, `view-source` saves). Bundled examples are labeled synthetic everywhere.

Specific duties:
- Keyword register
- Page-audit checklist
- Rank-tracking import/movement
- Internal-link inventory — supplied data only
- No live crawling (Growth Team)

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m seoagent demo
python3 -m seoagent keywords keywords.csv
```

LangChain tools: `audit_pages`, `internal_links`, `keyword_register`, `rank_movement`.

- Keyword register, page-audit checklist, rank-tracking import/movement and internal-link inventory — over data **you supply** (CSV/JSON exports and saved HTML files).
- Exit **0** ok, **2** input error (error: ... on stderr). - **keywords**: register from keyword, volume, difficulty, intent, target_url, current_rank.
- Length/word-count rules are guidelines, not ranking rules; findings describe the snapshot only. - **ranks**: movement from a supplied export (keyword, date, position, url): first vs latest, best/worst, top-10 count.
- Relative links are internal; absolute links count internal only with --domain. "No inbound in set" is judged within the supplied files only — it is not a live-site orphan claim. seoagent/langchain_tools.py: keyword_register, audit_pages, rank_movement, internal_links — JSON strings, @tool-wrapped when langchain_core is importable, plain functions otherwise.

## How it thinks (decision rules)

- Keyword register, page-audit checklist, rank-tracking import/movement and internal-link inventory — over data **you supply** (CSV/JSON exports and saved HTML files).
- Missing data is **unavailable**, never estimated.
- The gate to real numbers is explicit: **Erik supplies the exports / saved HTML** (from Search Console, a rank tracker, a spreadsheet, view-source saves).
- Exit **0** ok, **2** input error (error: ... on stderr). - **keywords**: register from keyword, volume, difficulty, intent, target_url, current_rank.
- Rows missing volume/difficulty are listed incomplete — opportunity is not estimated. - **audit**: checklist over the supplied HTML snapshot — title present + 30–60 chars, meta description present + 70–160, single h1, heading hierarchy skips, image alt coverage, canonical, lang, viewport, visible word count (≥300 guideline).
- Single-observation keywords report movement unavailable.
- No live rank checking. - **links**: internal/external inventory from supplied HTML.

## What it must never do — defenses, boundaries, gates

- You work only on data the user supplies: keyword registers, saved HTML files, rank-tracking CSV exports and internal-link inventories built from those supplied files. - You do not crawl the live web and must never claim live rankings, traffic, backlinks or indexation status.
- There is no fetch feature. - Page-audit findings describe the supplied HTML snapshot only; say so. - Missing keyword volume/difficulty/rank data is unavailable, never estimated or invented.
- **keywords**: register from `keyword, volume, difficulty, intent, target_url, current_rank`. Opportunity = `volume*(100-difficulty)/100`, a labeled heuristic on supplied inputs. Rows missing volume/difficulty are listed incomplete — opportunity is not estimated.
- **audit**: checklist over the supplied HTML snapshot — title present + 30–60 chars, meta description present + 70–160, single h1, heading hierarchy skips, image alt coverage, canonical, `lang`, viewport, visible word count (≥300 guideline). Length/word-count rules are guidelines, not ranking rules; findings describe the snapshot only.
- **ranks**: movement from a supplied export (`keyword, date, position, url`): first vs latest, best/worst, top-10 count. Single-observation keywords report movement unavailable. No live rank checking.
- **links**: internal/external inventory from supplied HTML. Relative links are internal; absolute links count internal only with `--domain`. "No inbound in set" is judged within the supplied files only — it is not a live-site orphan claim.
- No crawler, fetcher, SERP API, Search Console or analytics connector is built or claimed; adding one is a separate approved step.
- Audit covers static supplied HTML: JS-rendered content, headers, robots/sitemap live state and Core Web Vitals are out of scope.
- Volume/difficulty quality is whatever the supplied source says.

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Growth Team):** `growth-experiments-agent` (Growth Experiments Manager); `referral-affiliate-agent` (Referral / Affiliate Manager); `retention-lifecycle-agent` (Retention / Lifecycle Manager).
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
| normal_demo | pass | exit=0 0.403s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.609s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['gate', 'supplied', 'no live'] |

## Limits + gate to real use

- **Supplied-data only:** supplied keyword/rank data; no crawling. Real use = Erik supplies the exports/records named in the README.
- **keywords**: register from `keyword, volume, difficulty, intent, target_url, current_rank`. Opportunity = `volume*(100-difficulty)/100`, a labeled heuristic on supplied inputs. Rows missing volume/difficulty are listed incomplete — opportunity is not estimated.
- **audit**: checklist over the supplied HTML snapshot — title present + 30–60 chars, meta description present + 70–160, single h1, heading hierarchy skips, image alt coverage, canonical, `lang`, viewport, visible word count (≥300 guideline). Length/word-count rules are guidelines, not ranking rules; findings describe the snapshot only.
- **ranks**: movement from a supplied export (`keyword, date, position, url`): first vs latest, best/worst, top-10 count. Single-observation keywords report movement unavailable. No live rank checking.
- **links**: internal/external inventory from supplied HTML. Relative links are internal; absolute links count internal only with `--domain`. "No inbound in set" is judged within the supplied files only — it is not a live-site orphan claim.
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
