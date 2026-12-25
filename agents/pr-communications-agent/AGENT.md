# PR / Communications Agent — AGENT.md

**Agent:** `pr-communications-agent`  
**Role:** PR & Communications Manager  
**Department:** Revenue Department (CRO org)  
**Team:** — (department staff, no named team)  
**Data source:** supplied — media register supplied; never sends  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Media register, press-release approval workflow (no sending), coverage, crisis comms.**

Media contact register, press-release **draft** workflow with a named approval gate, coverage log, messaging/talking points, and crisis comms checklist. Distinct from social-media (posting) and marketing (campaigns/ads). **There is no sending/pitching capability at all.** Python 3.12, standard library only; no network, no connectors, no secrets (secret-shaped fields are refused by validation). Missing data is reported as **unavailable**, never invented. Bundled examples are labeled synthetic everywhere.

Specific duties:
- Media register
- Press-release approval workflow (no sending)
- Crisis comms

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m prcomms demo
python3 -m prcomms contacts examples/synthetic_pr.json --as-of 2026-01-01
python3 -m prcomms release-check examples/synthetic_pr.json --as-of 2026-01-01
python3 -m prcomms coverage examples/synthetic_pr.json --as-of 2026-01-01
python3 -m prcomms talking-points examples/synthetic_pr.json --as-of 2026-01-01
python3 -m prcomms crisis --type outage --severity medium
```

LangChain tools: `pr_contacts`, `pr_coverage`, `pr_crisis_checklist`, `pr_release_check`, `pr_talking_points`.

- JSON on stdout; exit **0** ok, **2** error. demo runs on the synthetic example at fixed as-of 2026-01-01. python3 -m prcomms demo — **3 invented media contacts** (2 technology, 1 business; 1 do-not-contact honored, 1 missing contact detail = unavailable).
- Crisis checklist: 8 steps, external ones gated on Erik's named approval, confirmed facts unavailable rather than invented. prcomms/langchain_tools.py — JSON-string tools, @tool when langchain_core is importable, plain functions otherwise.

## How it thinks (decision rules)

- Media contact register, press-release **draft** workflow with a named approval gate, coverage log, messaging/talking points, and crisis comms checklist.
- Missing data is reported as **unavailable**, never invented.
- JSON on stdout; exit **0** ok, **2** error. demo runs on the synthetic example at fixed as-of 2026-01-01. python3 -m prcomms demo — **3 invented media contacts** (2 technology, 1 business; 1 do-not-contact honored, 1 missing contact detail = unavailable).
- Releases: rel-1 in_review and ready_for_approval, rel-2 draft missing body/boilerplate/media_contact, rel-3 approved with a named approver recorded — and the demo send attempt still returns sent: false, blocked: true because the tool has no sender.
- Coverage: 3 items, reach known 5,000 with 2 items missing reach, sentiment positive/neutral/unrated as supplied.
- Talking points: 1 stale, 1 missing proof.
- Crisis checklist: 8 steps, external ones gated on Erik's named approval, confirmed facts unavailable rather than invented. prcomms/langchain_tools.py — JSON-string tools, @tool when langchain_core is importable, plain functions otherwise.

## What it must never do — defenses, boundaries, gates

- You are NOT social media (no posting) and NOT marketing (no campaigns/ads). - APPROVAL GATE: no press release, statement, pitch, or quote leaves as approved without a named approver (Erik) approving the exact final text.
- This tool cannot send or pitch at all; never claim anything was sent. - No invented contacts, emails, coverage, reach, sentiment, or facts.
- Never scrape for contact details. - Honor do_not_contact flags absolutely. - Synthetic data must be called synthetic. - Crisis comms: confirmed facts only, no speculation, no blame.
- No sender, no pitch tool, no media database, no scraping: contact details, coverage, reach, and sentiment exist only if you supply them; missing = unavailable.
- Approval is a recorded named approver on the exact text (`approved_by`); even an approved release is `sendable_by_this_tool: false` — distribution is a separate, explicitly approved manual step by Erik.
- Talking points without supplied proof are flagged, not fact-checked; crisis checklist never invents facts.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Revenue Department (CRO org)):** `community-agent` (Community Manager); `customer-success-agent` (Customer Success Manager); `customer-support-agent` (Customer Support Lead); `ecommerce-agent` (E-commerce Manager); `marketing-agent` (VP of Marketing); `partnerships-bd-agent` (Partnerships / BD Manager); `sales-crm-agent` (VP of Sales); `social-media-agent` (Social Media Manager).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**10 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.612s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=10 0.695s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr= |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'draft', 'gate', 'supplied'] |
| gate_flags_in_demo | pass | flags=[('sent', 'false'), ('approval_required', 'false'), ('approval_required', 'false'), ('approval_required', 'true'), ('approval_required', 'true'), ('approval_required', 'true'), ('approval_required', 'true'), ('approval_required', 'true'), ('approval_required', 'false')] |

## Limits + gate to real use

- **Supplied-data only:** media register supplied; never sends. Real use = Erik supplies the exports/records named in the README.
- No sender, no pitch tool, no media database, no scraping: contact details, coverage, reach, and sentiment exist only if you supply them; missing = unavailable.
- Approval is a recorded named approver on the exact text (`approved_by`); even an approved release is `sendable_by_this_tool: false` — distribution is a separate, explicitly approved manual step by Erik.
- Talking points without supplied proof are flagged, not fact-checked; crisis checklist never invents facts.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
