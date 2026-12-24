# Documentation Agent

Docs inventory, freshness/staleness by updated date + linked version,
a changelog builder from supplied entries or supplied git log text, a
broken-link check on **local files only**, and a coverage checklist over
a JSON store **you own**. Python 3.12, standard library only; no
database, no connectors, no network. Original code, no vendor branding.

External links are skipped, never fetched — this tool never claims an
external link works or is broken. Changelog text comes only from what
you supply. The bundled example is labeled synthetic everywhere it
appears; missing values are **unavailable** with a reason, never guessed.

## Quick start

```bash
cd ~/workspace/documentation-agent
python3 -m docmgr demo                                       # labeled synthetic sample
python3 -m docmgr add doc --title "Getting started" --path docs/start.md \
    --version v2.0 --updated 2026-12-20 --topic getting-started --topic install
python3 -m docmgr add topic --topic security                 # required topic
python3 -m docmgr add entry --version v2.0 --type added \
    --text "Bulk invite flow" --date 2026-12-20
python3 -m docmgr list                                       # store as JSON
python3 -m docmgr freshness [--as-of 2026-12-24] [--stale-after-days 90]
python3 -m docmgr coverage                                   # topic checklist
python3 -m docmgr changelog --version v2.0                   # from store entries
git log --oneline -50 > /tmp/log.txt
python3 -m docmgr changelog --git-log-file /tmp/log.txt --version v2.1
python3 -m docmgr links path/to/docs                         # local .md link check
python3 -m docmgr report [--links-dir path/to/docs] [--format json]
python3 -m unittest discover -s tests -v                     # 12 tests
# All store commands accept --store path/to/store.json
```

JSON on stdout except `report`/`changelog` (Markdown by default). Exit
codes: **0** ok (unavailable values are reported in-band), **2**
usage/input error with a clean `error: ...` on stderr.

## Architecture

```
docs-store.json ─▶ core.py     store load/save + validation, freshness,
                               changelog + git-log parse, link check,
                               coverage
                   report.py   report assembly + Markdown rendering
cli.py             argparse: demo/add/list/freshness/changelog/links/
                   coverage/report
langchain_tools.py 5 tools over the same modules (plain functions if
                   langchain_core is absent) + SYSTEM_PROMPT
```

## Model and definitions (and their limits)

- **Inventory**: title, path, linked version, updated date, owner,
  category, topic tags, status (published/draft/deprecated).
- **Freshness**: age in days from `updated` to a supplied `--as-of`
  (default today; pass it for reproducible reports). Stale = age over
  `--stale-after-days` (default 90) **or** linked version ≠ the store's
  `current_version`. Missing updated date → freshness unavailable;
  missing doc version or current version → version link unavailable.
  Future updated dates are flagged, not trusted.
- **Changelog builder**: supplied entries (version, type
  added/changed/fixed/removed/deprecated/security, text, date) grouped
  into Markdown. Or parse supplied `git log --oneline` text:
  conventional-commit prefixes map to types (`feat`→added, `fix`→fixed,
  `security`→security, …), merge commits are skipped, and anything else
  is `changed` labeled `[unclassified]` — never silently categorized.
  No entries → says so instead of inventing notes.
- **Broken-link check**: scans local `.md` files for Markdown links,
  resolves relative targets against the file's directory, and reports
  missing targets. `http(s):`, `mailto:`, `tel:` and pure `#anchor`
  links are counted as skipped and **never fetched**.
- **Coverage checklist**: required topics vs topic tags on **published**
  docs only (a draft does not cover a topic). No required topics
  recorded → coverage unavailable, not 100%.

## LangChain tools

`docmgr/langchain_tools.py`: `docs_report(store_path, as_of)`,
`docs_freshness(store_path, as_of, stale_after_days)`,
`changelog_from_git_log(git_log_text, version)`,
`local_link_check(path)`, `topic_coverage(store_path)` — JSON strings,
wrapped with `@tool` when `langchain_core` is importable, plain
functions otherwise. `SYSTEM_PROMPT` (also `SYSTEM_PROMPT.md`) requires
stating as-of/threshold with staleness claims and calling synthetic data
synthetic every time its numbers are quoted.

## Demo (real run on labeled synthetic data)

`python3 -m docmgr demo` runs on `examples/synthetic_docs.json` plus
`examples/sample_docs/` (as-of fixed at 2026-12-24) — **generated sample
data, not Erik's or any real docs inventory** (see
`examples/README.md`). Rerun 2026-12-24:

- Inventory: 5 docs, current version v2.0; **DOC-2 stale** (145 days
  old, linked v1.5), DOC-3 freshness unavailable (no updated date),
  DOC-1 fresh at 4 days
- Coverage: **3/5 topics = 60%**; missing troubleshooting (draft only)
  and security (no doc)
- Local links: 2 files, 3 local links checked, **1 broken**
  (`missing-page.md`, deliberately), 2 external/anchor skipped
- Changelog v2.0: 6 entries — 2 added, 1 changed, 2 fixed, 1 security

## Testing

12 tests, `python3 -m unittest discover -s tests`, stdlib `unittest`:
freshness by date + version, configurable threshold, changelog grouping,
git-log parsing with unclassified labeling, empty-changelog honesty,
local link check counts, coverage published-only, validation, CLI demo
numbers, add/coverage/changelog roundtrip, exit codes, Markdown report,
LangChain tools as plain functions.

## Honest limits / gates

- **Real data gate:** Erik maintains the store and points `links` at
  real local docs. No docs-platform, CMS, or git-host connectors are
  built or claimed; adding one is a separate, explicitly-approved step.
- Freshness measures dates and version tags you recorded, not whether
  the content is actually correct. A doc updated yesterday can still be
  wrong; a stale flag is a review prompt, not a verdict.
- Link check covers inline Markdown links in `.md` files only —
  reference-style links, HTML `<a href>`, and anchors inside target
  files are not verified.
- Single JSON file, last-writer-wins. Keep it in git if history matters.

## License

MIT — see LICENSE.
