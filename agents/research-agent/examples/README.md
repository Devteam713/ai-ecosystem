# Examples — SYNTHETIC sample documents

Every file in this directory is **synthetic, generated sample data**.
The studies, authors, publishers, and numbers are invented for
demonstration; they are **not real research** and not Erik's records.
Every number derived from them describes the sample only.

- `synthetic_journal_study.md` — fake peer-reviewed study (productivity
  +12%), with author/date/publisher/primary metadata.
- `synthetic_industry_report.md` — fake industry report (+11%).
- `synthetic_government_stats.md` — fake government release (+10%,
  plus a single-source office-occupancy claim).
- `synthetic_vendor_blog.md` — fake vendor blog claiming **−8%**, the
  deliberate contradiction, with missing author/date/publisher metadata
  so the quality rubric scores it low.
- `synthetic_urls.txt` — example URL list. Not fetched unless you pass
  `--fetch-urls` explicitly.

Run: `python3 -m researchagent demo`
