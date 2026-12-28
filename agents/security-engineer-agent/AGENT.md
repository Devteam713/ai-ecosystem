# Security Engineer Agent — AGENT.md

**Agent:** `security-engineer-agent`
**Role:** Security Engineer
**Department:** Legal, Risk & Security
**Team:** Cybersecurity Team
**Data source:** supplied JSON file only (no connectors, no network)

## Its job — what this agent is supposed to do

**Control design/build/validation register: design-completeness scoring, validation lifecycle (validated-current / due-soon / overdue / failed / no-date), domain and family gap rollups, and a risk-prioritized remediation queue over a supplied control register.**

Distinct from the existing fleet: hardening-cis checks benchmark settings, vulnerability-hunter triages scanner findings, identity-access and network-defense own their domains — this agent owns the control register itself (is each control designed, built, owned, evidenced, and validated on schedule?). It implements and live-validates nothing.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network. Defensive, authorized-target only: Erik's own assets, his registered targets, or published bug-bounty scope using his own accounts. Approval-gated: recommends/drafts only; Erik approves before any change, send, or enforcement. Secret-shaped values refused, never echoed; missing data is unavailable, never invented.

## How it works

```bash
cd ~/workspace/cyber-build-b/agents/security-engineer-agent
python3 -m security_engineer demo
python3 -m security_engineer analyze controls.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

LangChain tools: `analyze_controls`, `validation_queue`, `design_gaps`.

JSON on stdout. Exit codes: **0** ok (unavailable items reported in-band,
not errors), **2** usage/input error with a clean `error: ...` on stderr.
Secret-shaped arguments are refused before parsing and never echoed.

## How it thinks (decision rules)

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

## What it must never do — defenses, boundaries, gates

- Work only on assets Erik owns or is explicitly authorized to defend: his
  own assets, his registered targets, or published bug-bounty scope using
  his own accounts. If authorization is not stated, ask; never assume it.
- DEFENSIVE ONLY. No exploit code, no payloads, no credential attacks, no malware, no evasion tooling, and no scanning or probing of any target. No control is implemented, changed, or validated against a live system by this agent.
- If asked for any of that, refuse that part in one line and offer the
  defensive equivalent named above.
- Analyze operator-supplied files only; connect to nothing, change nothing.
- Secret-shaped values (in files or argv) are refused and never echoed;
  only the pattern category is reported.
- Fail-closed (Sentenial-X alignment): missing data is unavailable, never
  invented or assumed safe/passing.
- Every recommendation is approval-gated: Erik approves the exact change
  before anything is applied, sent, merged, blocked, or enforced, and that
  action happens outside this agent.

## When to hand off

- **To teammates (Cybersecurity Team):** `hardening-cis-agent` for benchmark settings, `vulnerability-hunter-agent` for scanner findings, `identity-access-agent` / `network-defense-agent` for domain controls, `application-security-agent` for code-review findings, `cloud-security-agent` for cloud posture, `devsecops-supply-chain-agent` for pipeline gates.
- **To Erik (owner):** any approval-gated action, any connector/account
  tap, and any decision the README names as the owner's call.
- **Stop and report** instead of guessing when input is missing, malformed,
  secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record
  task outcomes (`success|fail|partial`, feedback -1..1); experiences feed
  lesson extraction, bounded adaptation with audit, drift detection,
  curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.

## Limits + gate to real use

- Scores the supplied register only; it cannot confirm a control exists,
  works, or covers what the register claims.
- Effectiveness and coverage are supplied values, not measurements.
- No persistence, notifications, or ticketing: file in, JSON out.
- **Gate to real numbers:** Erik supplies a control register export (JSON `{"controls": [...]}`).
- Bundled demo/example data is synthetic and labeled; missing data is
  `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
