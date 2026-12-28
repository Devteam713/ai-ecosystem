# Application Security Agent

**Secure code-review findings triage: OWASP Top 10 (2021) mapping, per-severity remediation SLA clocks with breach flags, and a risk-prioritized fix queue over supplied findings.**

Distinct from vulnerability-hunter (scanner findings generally) and engineering-devops/release-engineering (delivery): this agent is application-layer only — supplied code-review/SAST findings mapped to OWASP categories with fix SLAs. It reads no source code and runs no scanner.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary — defensive, authorized-target only

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. Approval-gated: recommends/drafts only; Erik approves before any change, send, or enforcement. Secret-shaped values refused, never echoed; missing data is unavailable, never invented. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning, probing, or live testing of any application. No source code is read or executed; findings are supplied data.

The gate to real numbers is explicit: **Erik supplies a code-review/SAST findings export (JSON `{"findings": [...]}`).** The bundled example data
is labeled synthetic everywhere it appears and is not Erik's data.

## Quick start

```bash
cd ~/workspace/cyber-build-b/agents/application-security-agent
python3 -m application_security demo
python3 -m application_security analyze findings.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **OWASP mapping:** supplied `A01`-`A10` code wins, then supplied category
  name, then keyword inference over title/description labeled
  `inferred_from_keywords`; otherwise unavailable, never silently guessed.
- **Severity:** critical/high/medium/low/info (aliases normalized) or a
  supplied CVSS-like 0-10 score mapped by standard bands (9+ critical,
  7+ high, 4+ medium, >0 low, 0 info).
- **SLA policy:** critical 7d, high 30d, medium 90d, low 180d, info none,
  from the supplied discovery date. Breached / due-within-7d / within-SLA;
  missing severity or date ⇒ `sla_unavailable`, never assumed met. Closed
  (fixed/false-positive/accepted-risk/…) findings leave the queue.
- **Priority:** severity rank x20, x1.5 if internet-exposed, x1.5 if
  sensitive data, +50 if SLA breached; unknown severity ⇒ unavailable.
- Duplicates (same id, or title+component+CWE) skipped and counted;
  secret-shaped rows refused by category only.

## Honest limits

- Triages supplied findings only; it cannot confirm a finding is real,
  exploitable, or fixed — that is review and retest work.
- Keyword OWASP inference can be wrong; it is labeled so a human can override
  by supplying the category.
- No ticketing, notifications, or persistence: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
