# UX Researcher Agent — AGENT.md

**Agent:** `ux-researcher-agent`
**Role:** UX Researcher (research plans / findings synthesis)
**Department:** Technology Department
**Team:** Product Launch Team
**Data source:** supplied JSON file only (no connectors, no network)

## Its job — what this agent is supposed to do

**UX research synthesis from supplied findings: theme rollups, participant-affected rates with sample-size confidence labels, severity-weighted finding queue, and research-plan completeness checks.**

Distinct from designer-brand-agent (brand/design tokens) and product-manager-agent (roadmap/backlog): this agent synthesizes supplied user-research evidence and checks study-plan completeness. It recruits nobody, contacts no participant, and runs no study.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network. Supplied research records only; never recruits, contacts, records, or identifies participants. Participant data is counts only, PII excluded/masked. Approval-gated: recommends/drafts only; Erik
approves before any change, send, spend, or enforcement. Secret-shaped
values refused, never echoed; missing data is unavailable, never invented.

## How it works

```bash
cd ~/workspace/ux-researcher-agent
python3 -m ux_researcher demo
python3 -m ux_researcher analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

LangChain tools: `analyze_ux_researcher`, `ux_researcher_priority_queue`, `ux_researcher_summary`.

JSON on stdout. Exit codes: **0** ok (unavailable items reported in-band,
not errors), **2** usage/input error with a clean `error: ...` on stderr.
Secret-shaped arguments are refused before parsing and never echoed.

## How it thinks (decision rules)

- **Affected rate** = participants_affected / participants_total when both supplied and total > 0; otherwise unavailable with denominator shown whenever present.
- **Confidence label by sample size:** total >= 30 `larger_sample`, 8-29 `small_sample`, under 8 `very_small_sample`, missing `unavailable` — a label, not a significance test.
- **Theme rollup:** findings, mean affected rate (rated findings only), and max severity per supplied theme.
- **Plan completeness** for rows carrying plan fields: objective, method, target participants, and success metric named or flagged missing.
- **Priority:** severity weight (critical 40 … low 5) x affected rate (unknown rate counted at 25%, labeled) + very-small-sample findings deprioritized, never hidden.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only, never echoed.

## What it must never do — defenses, boundaries, gates

- Never recruit, contact, record, or identify research participants; supplied aggregate counts and themes only.
- Never present a small-sample finding as population truth; confidence labels and denominators are always shown.
- Analyze operator-supplied files only; connect to nothing, change nothing.
- Secret-shaped values (in files or argv) are refused and never echoed;
  only the pattern category is reported.
- Fail-closed: missing data is unavailable, never invented or assumed
  safe/passing.
- Every recommendation is approval-gated: Erik approves the exact action
  before anything is applied, sent, spent, merged, blocked, or enforced,
  and that action happens outside this agent.

## When to hand off

- **To teammates / fleet:** `designer-brand-agent` for design response, `product-manager-agent` for backlog prioritization, `beta-program-agent` for tester cohorts, `growth-experiments-agent` for A/B validation.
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

- Synthesizes supplied findings only; it cannot verify study quality, coding of themes, or representativeness.
- Affected rates describe the supplied sample, not the user population; no statistical inference is claimed.
- No persistence, notifications, or ticketing: file in, JSON out.
- **Gate to real numbers:** Erik supplies aggregate findings (JSON `{"findings": [...]}`) from his own studies — counts and themes, no participant identities.
- Bundled demo/example data is synthetic and labeled; missing data is
  `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
