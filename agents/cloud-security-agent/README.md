# Cloud Security Agent

**Cloud configuration posture scoring from supplied findings: IAM, storage, network, logging, encryption, and compute categories scored with dangerous-combination flags and a remediation queue — with no cloud connection.**

Distinct from network-defense (LAN/on-prem) and identity-access (workforce identity): this agent scores cloud configuration posture from an exported findings file Erik supplies. It holds no cloud credentials, connects to no account, and changes no configuration.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary — defensive, authorized-target only

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. Approval-gated: recommends/drafts only; Erik approves before any change, send, or enforcement. Secret-shaped values refused, never echoed; missing data is unavailable, never invented. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning or probing of any cloud account or resource. No cloud API is called and no configuration is changed.

The gate to real numbers is explicit: **Erik supplies a cloud configuration findings export (JSON `{"findings": [...]}`) from his own account tooling.** The bundled example data
is labeled synthetic everywhere it appears and is not Erik's data.

## Quick start

```bash
cd ~/workspace/cyber-build-b/agents/cloud-security-agent
python3 -m cloud_security demo
python3 -m cloud_security analyze cloud-findings.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Category:** supplied iam/storage/network/logging/encryption/compute
  wins; keyword inference over service/resource/title is labeled
  `inferred_from_keywords`; otherwise `other` with basis unavailable.
- **Posture score per category:** 100 minus open-finding severity deductions
  (critical 40 / high 25 / medium 12 / low 5 / info 1) minus 10 per open
  combination-flagged finding, floored at 0. Basis shown per category.
- **No findings supplied for a category ⇒ score unavailable, not 100** —
  absence of data is not good posture. Overall score is the mean of scored
  categories only.
- **Combination flags** from supplied booleans only: public+unencrypted,
  public storage, privileged without MFA, wildcard policy, public network
  exposure. Missing booleans are assumed neither safe nor unsafe.
- Pass/fixed/accepted findings deduct nothing and leave the queue;
  duplicates skipped and counted; secret-shaped rows refused by category.

## Honest limits

- Scores supplied findings only; it cannot confirm current cloud
  configuration — only a fresh export from Erik's own account can.
- Scores are a stated deduction formula over supplied severities, not a
  compliance certification.
- No ticketing, notifications, or persistence: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
