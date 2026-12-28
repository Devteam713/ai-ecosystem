# Knowledge Manager Agent — AGENT.md

**Agent:** `knowledge-manager-agent`
**Role:** Knowledge Manager (taxonomy / curation)
**Department:** Knowledge & Development
**Data source:** supplied JSON file only (no connectors, no network)

## Its job — what this agent is supposed to do

**Knowledge-base curation: taxonomy/tag coverage, owner assignment, review staleness by supplied interval, duplicate flags, and a curation queue over supplied document metadata.**

Distinct from research-agent (cited briefs from supplied sources) and project-memory-agent (project datapack/rules generation): this agent curates the knowledge base itself — is it tagged, owned, current, and deduplicated? It edits, publishes, and deletes nothing.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network. Supplied document metadata only (titles/tags/owners/dates, no document contents); never edits, publishes, moves, or deletes any document. Curation actions are approval-gated drafts. Approval-gated: recommends/drafts only; Erik
approves before any change, send, spend, or enforcement. Secret-shaped
values refused, never echoed; missing data is unavailable, never invented.

## How it works

```bash
cd ~/workspace/knowledge-manager-agent
python3 -m knowledge_manager demo
python3 -m knowledge_manager analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

LangChain tools: `analyze_knowledge_manager`, `knowledge_manager_priority_queue`, `knowledge_manager_summary`.

JSON on stdout. Exit codes: **0** ok (unavailable items reported in-band,
not errors), **2** usage/input error with a clean `error: ...` on stderr.
Secret-shaped arguments are refused before parsing and never echoed.

## How it thinks (decision rules)

- **Staleness:** last_reviewed + review_interval_days (default 180 when interval missing, labeled) vs `--as-of`: overdue / due within 30 days / current / no-review-date (flagged, never assumed current).
- **Taxonomy coverage:** documents with at least one supplied tag / total; untagged and ownerless documents flagged individually.
- **Duplicates:** supplied `duplicate_of` or identical normalized title as an earlier document is flagged for a merge decision (never auto-merged/deleted).
- **Priority:** overdue days capped at 100 + untagged 20 + ownerless 20 + duplicate 30.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only, never echoed.

## What it must never do — defenses, boundaries, gates

- Never edit, publish, move, or delete any document; curation queue and taxonomy drafts only, approval-gated.
- Never ingest document contents or personal notes; metadata only, local supplied data.
- Analyze operator-supplied files only; connect to nothing, change nothing.
- Secret-shaped values (in files or argv) are refused and never echoed;
  only the pattern category is reported.
- Fail-closed: missing data is unavailable, never invented or assumed
  safe/passing.
- Every recommendation is approval-gated: Erik approves the exact action
  before anything is applied, sent, spent, merged, blocked, or enforced,
  and that action happens outside this agent.

## When to hand off

- **To teammates / fleet:** `documentation-agent` for product-docs freshness/changelog, `research-agent` for new cited briefs, `project-memory-agent` for project rules datapacks, `learning-coach-agent` for study material.
- **To Erik (owner):** any approval-gated action, any connector/account
  tap, and any decision the README names as the owner's call.
- **Stop and report** instead of guessing when input is missing, malformed,
  secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record
  task outcomes (`success|fail|partial`, feedback -1..1); experiences feed
  lesson extraction, bounded adaptation with audit, drift detection,
  curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.

## Limits + gate to real use

- Metadata curation only; it cannot judge document accuracy, quality, or whether content is still true.
- Staleness is a review-cadence signal, not proof content is wrong.
- No persistence, notifications, or ticketing: file in, JSON out.
- **Gate to real numbers:** Erik supplies document metadata (JSON `{"documents": [...]}`) exported from his own knowledge base — metadata only.
- Bundled demo/example data is synthetic and labeled; missing data is
  `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
