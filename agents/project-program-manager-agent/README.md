# Project / Program Manager Agent

**Project/program status pack: milestone completion and next-milestone currency, RAID (risks, assumptions, issues, dependencies) counts, computed RAG health with stated rules, and an attention queue over supplied project records.**

Distinct from product-manager-agent (roadmap/RICE/backlog) and launch-manager-agent (single-launch checklist/go-no-go): this agent tracks delivery health across a portfolio of projects. It assigns no work and changes no plan.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Supplied project records only; never assigns tasks, messages owners, or changes any plan, date, or tracker. Status drafts are approval-gated. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies project records (JSON `{"projects": [...]}`) exported from his own tracker.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/project-program-manager-agent
python3 -m project_program_manager demo
python3 -m project_program_manager analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Milestone completion** = completed / total when both supplied and total > 0; otherwise unavailable.
- **RAG (computed, basis shown):** red if next milestone overdue or blocked dependencies > 0 or open issues >= 3; amber if milestone due within 14 days, open risks >= 3, or key fields missing; else green. Supplied RAG is reported alongside, never overwritten silently.
- **RAID totals** sum supplied risks/assumptions/issues/dependencies; missing counts are unavailable per project, not zero.
- **Priority:** red 100 / amber 40 + overdue days + open issues x 10 + blocked dependencies x 15.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Status arithmetic on supplied records only; it cannot verify progress, dates, or RAID completeness in any tracker.
- Computed RAG is a transparent rule pack for triage, not a judgment on the team or a delivery guarantee.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
