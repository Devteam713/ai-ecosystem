# Security Architect Agent

**Security architecture design review: STRIDE threat-model completeness per component, identified vs mitigated threat counts, trust-boundary and data-classification coverage, and overdue design-review tracking over supplied design records.**

Distinct from security-engineer-agent (control register design/build/validation lifecycle): this agent reviews system designs themselves — are threats modeled across all six STRIDE categories, are mitigations recorded, is the review current? It designs nothing into production and approves no architecture.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies design/component records (JSON `{"components": [...]}`) from his own architecture reviews.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/security-architect-agent
python3 -m security_architect demo
python3 -m security_architect analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **STRIDE completeness** = supplied categories covered / 6 (spoofing, tampering, repudiation, information_disclosure, denial_of_service, elevation_of_privilege); unrecognized category names are flagged, never silently counted.
- **Residual threats** = threats_identified - threats_mitigated when both supplied; negative or missing inputs are unavailable/flagged, never assumed mitigated.
- **Review state** vs `--as-of`: overdue / due within 30 days / current / no-date-supplied (flagged, never assumed reviewed).
- **Priority:** criticality weight (critical 4 … low 1, unknown 2) x (STRIDE gaps x 10 + residual threats x 5) + overdue 100 / no-date 40.
- Missing trust boundary or data classification on a critical/high component is flagged as a design gap, not filled in by assumption.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Reviews supplied design records only; it cannot confirm the design matches the built system or that mitigations work.
- STRIDE coverage is a completeness checklist, not proof threats were found; an empty category may mean unexamined, which is exactly what the gap flag surfaces.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
