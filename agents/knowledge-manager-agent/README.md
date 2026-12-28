# Knowledge Manager Agent

**Knowledge-base curation: taxonomy/tag coverage, owner assignment, review staleness by supplied interval, duplicate flags, and a curation queue over supplied document metadata.**

Distinct from research-agent (cited briefs from supplied sources) and project-memory-agent (project datapack/rules generation): this agent curates the knowledge base itself — is it tagged, owned, current, and deduplicated? It edits, publishes, and deletes nothing.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Supplied document metadata only (titles/tags/owners/dates, no document contents); never edits, publishes, moves, or deletes any document. Curation actions are approval-gated drafts. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies document metadata (JSON `{"documents": [...]}`) exported from his own knowledge base — metadata only.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/knowledge-manager-agent
python3 -m knowledge_manager demo
python3 -m knowledge_manager analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Staleness:** last_reviewed + review_interval_days (default 180 when interval missing, labeled) vs `--as-of`: overdue / due within 30 days / current / no-review-date (flagged, never assumed current).
- **Taxonomy coverage:** documents with at least one supplied tag / total; untagged and ownerless documents flagged individually.
- **Duplicates:** supplied `duplicate_of` or identical normalized title as an earlier document is flagged for a merge decision (never auto-merged/deleted).
- **Priority:** overdue days capped at 100 + untagged 20 + ownerless 20 + duplicate 30.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Metadata curation only; it cannot judge document accuracy, quality, or whether content is still true.
- Staleness is a review-cadence signal, not proof content is wrong.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
