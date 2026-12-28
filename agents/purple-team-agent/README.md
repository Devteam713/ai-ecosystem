# Purple Team Agent

**Joint red/blue exercise design and scoring: planned vs detected/prevented technique outcomes, detection and prevention rates, mean time to detect, authorization-reference checks, and open-lessons tracking over supplied exercise records.**

Distinct from detection-validation-agent (test-case register and detection-gap scoring for individual cases) and red-team-planner-agent (authorization/RoE planning): this agent scores whole joint exercises after the fact and tracks whether lessons actually closed. It runs no exercise and executes no technique.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. No exploit code, payloads, credential attacks, malware, evasion tooling, or scanning/probing of any target. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies exercise records (JSON `{"exercises": [...]}`) with authorization references from his own joint exercises.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/purple-team-agent
python3 -m purple_team demo
python3 -m purple_team analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **Detection rate** = detected / planned techniques and **prevention rate** = prevented / planned, only when both counts are supplied and planned > 0; otherwise unavailable, never assumed.
- **Authorization fail-closed:** an exercise with no `authorization_ref` is flagged `authorization_ref_missing` and excluded from headline rates (counted separately), never treated as authorized.
- **Exercise score (0-100):** detection rate x 60 + prevention rate x 25 + lessons-closed share x 15, each component unavailable (score unavailable) if its inputs are missing.
- **Priority:** unauthorized/missing-ref 200 + (100 - detection rate) + open lessons x 10 + mean-time-to-detect over 60 minutes flagged.
- Technique names are labels from the supplied record only; no technique is executed, simulated against a live system, or described as a payload.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Scores supplied exercise records only; it cannot confirm an exercise happened, was authorized beyond the supplied reference, or that detections fired as recorded.
- Rates are only as honest as the supplied planned/detected counts; a small planned count makes rates volatile and is reported with its denominator.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
