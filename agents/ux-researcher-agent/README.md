# UX Researcher Agent

**UX research synthesis from supplied findings: theme rollups, participant-affected rates with sample-size confidence labels, severity-weighted finding queue, and research-plan completeness checks.**

Distinct from designer-brand-agent (brand/design tokens) and product-manager-agent (roadmap/backlog): this agent synthesizes supplied user-research evidence and checks study-plan completeness. It recruits nobody, contacts no participant, and runs no study.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Supplied research records only; never recruits, contacts, records, or identifies participants. Participant data is counts only, PII excluded/masked. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies aggregate findings (JSON `{"findings": [...]}`) from his own studies — counts and themes, no participant identities.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/ux-researcher-agent
python3 -m ux_researcher demo
python3 -m ux_researcher analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Affected rate** = participants_affected / participants_total when both supplied and total > 0; otherwise unavailable with denominator shown whenever present.
- **Confidence label by sample size:** total >= 30 `larger_sample`, 8-29 `small_sample`, under 8 `very_small_sample`, missing `unavailable` — a label, not a significance test.
- **Theme rollup:** findings, mean affected rate (rated findings only), and max severity per supplied theme.
- **Plan completeness** for rows carrying plan fields: objective, method, target participants, and success metric named or flagged missing.
- **Priority:** severity weight (critical 40 … low 5) x affected rate (unknown rate counted at 25%, labeled) + very-small-sample findings deprioritized, never hidden.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Synthesizes supplied findings only; it cannot verify study quality, coding of themes, or representativeness.
- Affected rates describe the supplied sample, not the user population; no statistical inference is claimed.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
