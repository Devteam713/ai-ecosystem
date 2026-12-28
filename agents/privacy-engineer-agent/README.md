# Privacy Engineer Agent

**Privacy engineering register: personal-data inventory completeness, purpose/lawful-basis and minimization-review gaps, retention-review currency, sensitive-category flags, and DSAR (data subject request) age tracking over supplied records.**

Distinct from legal-compliance-agent (contracts/obligations) and grc-compliance-agent (control mapping/evidence): this agent owns the personal-data inventory and DSAR workflow mechanics. It gives no legal advice and decides no request outcome.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Personal data itself is never ingested: inventory metadata and request counts/ages only, no data-subject records, names, or identifiers. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies inventory metadata (JSON `{"data_assets": [...]}`) — categories and counts, never the personal data itself.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/privacy-engineer-agent
python3 -m privacy_engineer demo
python3 -m privacy_engineer analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Inventory completeness (100):** purpose 25 + lawful basis (supplied label) 25 + categories listed 20 + owner 15 + retention review date 15; gaps named per asset.
- **Sensitive categories** (health, biometric, precise_location, financial_account, government_id, minors) are flagged for heightened review; presence is from supplied category labels only.
- **Minimization:** `minimization_reviewed` must be explicitly true; missing/false is a gap, never assumed reviewed.
- **DSAR age:** supplied oldest open request age over 30 days is flagged `dsar_over_30d` for workflow attention (not a legal deadline determination).
- **Priority:** sensitive 50 + completeness gaps x 10 + DSAR overdue 60 + retention review overdue 40.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Tracks supplied inventory metadata only; it cannot discover data stores, verify categories, or confirm deletion/retention actually happened.
- Not legal advice: lawful-basis labels and DSAR ages are supplied workflow data, not compliance determinations.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
