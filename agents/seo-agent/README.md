# SEO Agent

Keyword register, page-audit checklist, rank-tracking import/movement and
internal-link inventory — over data **you supply** (CSV/JSON exports and
saved HTML files). Python 3.12, standard library only. **No live crawling**: there is no fetch feature at all, and nothing here claims
live rankings, traffic, backlinks or indexation. Missing data is
**unavailable**, never estimated. Original code, no vendor branding.

The gate to real numbers is explicit: **Erik supplies the exports / saved
HTML** (from Search Console, a rank tracker, a spreadsheet, `view-source`
saves). Bundled examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/seo-agent
python3 -m seoagent demo
python3 -m seoagent keywords keywords.csv
python3 -m seoagent audit    page1.html page2.html
python3 -m seoagent ranks    rank_export.csv
python3 -m seoagent links    page1.html page2.html [--domain example.com]
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## What each command does (and its limits)

- **keywords**: register from `keyword, volume, difficulty, intent,
  target_url, current_rank`. Opportunity = `volume*(100-difficulty)/100`,
  a labeled heuristic on supplied inputs. Rows missing volume/difficulty
  are listed incomplete — opportunity is not estimated.
- **audit**: checklist over the supplied HTML snapshot — title present +
  30–60 chars, meta description present + 70–160, single h1, heading
  hierarchy skips, image alt coverage, canonical, `lang`, viewport,
  visible word count (≥300 guideline). Length/word-count rules are
  guidelines, not ranking rules; findings describe the snapshot only.
- **ranks**: movement from a supplied export (`keyword, date, position,
  url`): first vs latest, best/worst, top-10 count. Single-observation
  keywords report movement unavailable. No live rank checking.
- **links**: internal/external inventory from supplied HTML. Relative
  links are internal; absolute links count internal only with
  `--domain`. "No inbound in set" is judged within the supplied files
  only — it is not a live-site orphan claim.

## LangChain tools

`seoagent/langchain_tools.py`: `keyword_register`, `audit_pages`,
`rank_movement`, `internal_links` — JSON strings, `@tool`-wrapped when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT.md` forbids live-data claims.

## Demo (synthetic)

`python3 -m seoagent demo` on the synthetic examples (**synthetic
sample data**, rerun 2026-12-24): keyword opportunity — "synthetic
widget guide" 1632.0 > "widget vs gadget" 767.0 > "buy synthetic
widgets" 396.0, "cheap widgets near me" incomplete (volume missing).
Audit: synthetic_page.html passes 10/11 checks (1 image missing alt,
422 words); synthetic_about.html passes 3/11 (deliberate failures).
Ranks: "synthetic widget guide" 21→14 (+7), "widget vs gadget" 12→9
(+3), 1 keyword in top 10; single-observation keyword movement
unavailable. Links: 3 internal targets with inbound counts, no
supplied page without inbound in-set. 11 tests, all passing.

## Honest limits / gates

- No crawler, fetcher, SERP API, Search Console or analytics connector
  is built or claimed; adding one is a separate approved step.
- Audit covers static supplied HTML: JS-rendered content, headers,
  robots/sitemap live state and Core Web Vitals are out of scope.
- Volume/difficulty quality is whatever the supplied source says.

## License

MIT — see LICENSE.
