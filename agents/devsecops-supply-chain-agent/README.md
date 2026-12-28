# DevSecOps / Supply Chain Agent

**DevSecOps / supply-chain evidence review: SBOM completeness, dependency provenance and license flags, CI gate policy, and a signed-artifact checklist rolled into an approval-gated release-readiness verdict over supplied data.**

Distinct from engineering-devops and release-engineering (building and shipping): this agent judges whether supplied evidence — SBOM, gate results, artifact signing/provenance flags — says a release is safe to approve. It fetches no registry, verifies no signature, runs no pipeline, and blocks nothing itself.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary — defensive, authorized-target only

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. Approval-gated: recommends/drafts only; Erik approves before any change, send, or enforcement. Secret-shaped values refused, never echoed; missing data is unavailable, never invented. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning or probing of any registry, repository, or pipeline. Nothing is merged, blocked, signed, or released by this agent.

The gate to real numbers is explicit: **Erik supplies SBOM/dependency data plus CI gate results and artifact flags (JSON `{"components": [...], "gates": [...], "artifacts": [...]}`).** The bundled example data
is labeled synthetic everywhere it appears and is not Erik's data.

## Quick start

```bash
cd ~/workspace/cyber-build-b/agents/devsecops-supply-chain-agent
python3 -m devsecops_supply_chain demo
python3 -m devsecops_supply_chain analyze supply-chain.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **SBOM completeness per component:** name, version, purl, license,
  supplier, hash present — percent present, missing fields named.
- **License triage:** permissive (MIT/Apache-2.0/BSD/ISC/…) vs copyleft
  (GPL/LGPL/AGPL/MPL/…) vs unknown/other; a flag for review, not legal advice.
- **Outdated** only against a supplied `latest_version` (numeric version
  compare); no latest supplied ⇒ unavailable, never fetched.
- **CI gate policy:** required gates failing ⇒ blocking; required gates
  not-run/unknown ⇒ named; optional gates never block.
- **Signed-artifact checklist:** signed, signature_verified, sbom_attached,
  provenance_attested, digest_present — each supplied true/false/unavailable;
  anything not true is listed missing-or-unverified.
- **Verdict:** `not_ready_for_approval` if any blocking/unrun required gate,
  critical/high supplied vulnerability, or incomplete artifact checklist;
  `insufficient_evidence` if no required gates or no artifacts were supplied
  (absence is never ready); `ready_for_erik_approval` only on clean supplied
  evidence; no evidence at all ⇒ unavailable verdict.

## Honest limits

- Judges supplied evidence only; SBOM entries, gate results, and signing
  flags are taken as supplied, never fetched or cryptographically verified.
- Vulnerability data is whatever the supplied SBOM carries; it is not a
  vulnerability database lookup.
- No ticketing, notifications, or persistence: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
