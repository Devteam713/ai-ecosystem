# Bug Bounty Triage Agent

**Bug-bounty report triage for Erik's own programs: intake dedupe, in-scope checks, severity banding, age/SLA tracking, and approval-gated reward recommendations from a supplied reward policy over supplied report records.**

Distinct from vulnerability-hunter-agent (supplied scanner findings register) and penetration-tester-agent (authorized test execution checklist): this agent triages inbound researcher reports for programs Erik himself runs. It pays nothing, replies to no researcher, and validates no exploit.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Own programs only: reports against programs Erik does not run are flagged out of scope for this agent, never triaged for someone else's program. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies report records (JSON `{"reports": [...], "reward_policy": {...}}`) from a program he runs.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/bug-bounty-triage-agent
python3 -m bug_bounty_triage demo
python3 -m bug_bounty_triage analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Dedupe:** same normalized title + asset as an earlier report (or a supplied `duplicate_of`) is flagged `duplicate_candidate`; duplicates get no reward recommendation.
- **Scope fail-closed:** `asset_in_scope` must be explicitly true; false or missing means no reward recommendation and a scope flag, never assumed in scope.
- **Severity:** supplied word or CVSS-like 0-10 score mapped by standard bands; missing severity is unavailable and blocks a reward recommendation.
- **Reward recommendation** only from a supplied `reward_policy` band for the severity (midpoint, basis shown); no policy supplied = unavailable, never an invented amount. Always approval-gated.
- **Age:** days since `submitted` vs `--as-of`; open reports older than 14 days flagged for triage SLA.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Triages supplied report records only; it cannot confirm a vulnerability is real, reproducible, or in scope beyond the supplied fields.
- Reward midpoints are arithmetic on Erik's supplied policy, not a valuation of the finding; Erik approves any amount.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
