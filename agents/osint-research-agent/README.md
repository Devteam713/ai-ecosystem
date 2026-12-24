# OSINT Research Agent

Source register with provenance/reliability scoring, claim-verification
log, timeline and contradiction flags — over **public-source material
you supply** (CSV/JSON). Python 3.12, standard library only.
**No fetching or scraping code at all**: nothing here retrieves a URL, and
nothing claims a source was live-checked. Missing data is
**unavailable**, never estimated. Personal data in supplied text is
masked in output. Original code, no vendor branding.

Boundary: lawful use on **Erik's own matters only**, **public sources
only**. No doxxing, no third-party personal-data aggregation or
harvesting, no profiling private individuals, no legal conclusions.
The gate to real research is explicit: **Erik supplies the source
records** (title, publisher, reference, dates, his reliability rating).
Bundled examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/osint-research-agent
python3 -m osintagent demo
python3 -m osintagent sources        sources.csv
python3 -m osintagent claims         claims.csv
python3 -m osintagent contradictions claims.csv
python3 -m osintagent timeline       events.csv
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## What each command does (and its limits)

- **sources**: register from `source_id, title, publisher, reference,
  source_type, published_date, accessed_date, reliability,
  provenance_notes`. Reliability is **as supplied** (A–F grade or 1–5,
  normalized to a labeled 0–100 scale); if none was supplied the score
  is unavailable, not estimated. Provenance completeness = share of
  provenance fields present (publisher, reference, both dates, notes) —
  a record-keeping score, not a truth score. Accessed-before-published
  date anomalies are flagged.
- **claims**: verification log from `claim_id, claim, source_id, stance`
  (one row per source bearing on a claim; stance
  supports/contradicts/mentions, as supplied). Status summarizes the
  supplied stances: **supported** (≥1 supports, none contradicts),
  **contradicted** (≥1 contradicts; flagged when also supported),
  **unverified** (neither). This is bookkeeping over supplied stances,
  not a truth determination.
- **contradictions**: flags from the same claims file — claims with both
  supporting and contradicting sources, and claims resting on a single
  source. Flags point at records to re-examine; they resolve nothing.
- **timeline**: events from `date, event, source_id`, sorted; undated
  events listed separately as date unavailable; same-date event groups
  and gaps over 30 days flagged. Events are as supplied from the named
  sources; the timeline does not verify them.

## LangChain tools

`osintagent/langchain_tools.py`: `source_register`, `claim_log`,
`contradiction_flags`, `source_timeline` — JSON strings, `@tool`-wrapped
when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT.md` forbids live-retrieval claims and doxxing.

## Demo (synthetic)

`python3 -m osintagent demo` runs on the labeled synthetic examples in
`examples/` (fake sources, fake claims). See the demo output for
counts; README numbers are quoted from a real run, not hand-written.

## Honest limits / gates

- No fetcher, scraper, search API or archive connector is built or
  claimed; adding one is a separate approved step, and would still be
  public-sources-only.
- Reliability is only as good as the rating supplied; completeness
  measures the record, not the source.
- Masking is pattern-based (email/phone/ID patterns); review output
  before sharing.

## License

MIT — see LICENSE.
