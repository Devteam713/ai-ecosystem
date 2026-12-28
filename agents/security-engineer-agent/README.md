# Security Engineer Agent

**Control design/build/validation register: design-completeness scoring, validation lifecycle (validated-current / due-soon / overdue / failed / no-date), domain and family gap rollups, and a risk-prioritized remediation queue over a supplied control register.**

Distinct from the existing fleet: hardening-cis checks benchmark settings, vulnerability-hunter triages scanner findings, identity-access and network-defense own their domains — this agent owns the control register itself (is each control designed, built, owned, evidenced, and validated on schedule?). It implements and live-validates nothing.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary — defensive, authorized-target only

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. Approval-gated: recommends/drafts only; Erik approves before any change, send, or enforcement. Secret-shaped values refused, never echoed; missing data is unavailable, never invented. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning or probing of any target. No control is implemented, changed, or validated against a live system by this agent.

The gate to real numbers is explicit: **Erik supplies a control register export (JSON `{"controls": [...]}`).** The bundled example data
is labeled synthetic everywhere it appears and is not Erik's data.

## Quick start

```bash
cd ~/workspace/cyber-build-b/agents/security-engineer-agent
python3 -m security_engineer demo
python3 -m security_engineer analyze controls.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Design completeness (100):** owner 15 + family 10 + domain 10 + evidence
  20 + validation-due date 15 + effectiveness 15 + coverage 15; gaps named
  per control, basis shown.
- **Validation state** as of `--as-of`: retired > failed > no-date-supplied
  (flagged, never assumed current) > overdue > due within 30 days >
  validated-current (status validated + last-validated + due date ahead) >
  scheduled.
- **Effectiveness:** 0-100 supplied, 0-1 fraction scaled, or high/medium/low
  mapped 85/60/30 and labeled `word_mapped`; out-of-range is unavailable.
- **Priority:** criticality weight (critical 4 … low 1, unknown 2) x residual
  weakness (mean of 100-effectiveness and 100-coverage when both supplied;
  unknown effectiveness penalized at 70, never assumed strong) + overdue 100
  / failed 150 / no-date 40.
- Duplicate control ids are skipped and counted; secret-shaped rows are
  refused by category only.

## Honest limits

- Scores the supplied register only; it cannot confirm a control exists,
  works, or covers what the register claims.
- Effectiveness and coverage are supplied values, not measurements.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
