# Third-Party Risk Agent

**Vendor security risk tiers from supplied questionnaire completeness/scores, data-access level, criticality, certification expiry, and assessment currency, with a reassessment queue.**

Distinct from procurement-vendor-agent (buying: quotes, contracts, renewals, purchase approval): this agent assesses the security risk of vendors Erik already uses or is evaluating. It contacts no vendor and approves no purchase.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Questionnaire answers and certifications are supplied records only; nothing is sent to or fetched from any vendor. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies vendor records (JSON `{"vendors": [...]}`) with questionnaire and certification data he collected.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/third-party-risk-agent
python3 -m third_party_risk demo
python3 -m third_party_risk analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Questionnaire completeness** = answers_completed / answers_total when both supplied; a supplied score without completeness is labeled score-only.
- **Risk tier:** criticality + data-access level set inherent tier; weak questionnaire score (<60) or completeness (<70%) raises residual tier one step; missing inputs make the tier `unavailable`, never low by default.
- **Assessment currency:** overdue / due within 30 days / current / no-date-supplied vs `--as-of`; expired supplied certifications flagged by name and date.
- **Priority:** residual tier weight (critical 4 … low 1) x 25 + overdue 50 + expired certification 30 + incomplete questionnaire 20.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Scores supplied questionnaire/certification records only; it cannot verify answers, audit a vendor, or confirm a certification is genuine.
- Tier rules are a transparent triage heuristic, not a compliance determination.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
