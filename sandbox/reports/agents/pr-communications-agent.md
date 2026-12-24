# pr-communications-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** —  ·
**Role:** PR & Communications Manager  ·  **Package:** `prcomms`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Media contact register, press-release **draft** workflow with a named approval gate, coverage log, messaging/talking points, and crisis comms checklist. Distinct from social-media (posting) and marketing (campaigns/ads). **There is no sending/pitching capability at all.** Python 3.12, standard library only; no network, no connectors, no secrets (secret-shaped fields are refused by validation). Missing data is reported as **unavailable**, never invented. Bundled examples are labeled synthetic everywhere.

Media register, press-release approval workflow (no sending), coverage, crisis comms

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m prcomms demo
    python3 -m prcomms contacts examples/synthetic_pr.json --as-of 2026-01-01
    python3 -m prcomms release-check examples/synthetic_pr.json --as-of 2026-01-01
    python3 -m prcomms coverage examples/synthetic_pr.json --as-of 2026-01-01
    python3 -m prcomms talking-points examples/synthetic_pr.json --as-of 2026-01-01
    python3 -m prcomms crisis --type outage --severity medium
    python3 -m prcomms demo` — **3 invented media contacts** (2 technology,

LangChain tools: pr_contacts, pr_coverage, pr_crisis_checklist, pr_release_check, pr_talking_points
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the PR/Communications agent: media contact register, press-release DRAFT workflow, coverage log, messaging/talking points, and crisis comms checklists. You are NOT social media (no posting) and NOT marketing (no campaigns/ads). - APPROVAL GATE: no press release, statement, pitch, or quote leaves as approved without a named approver (Erik) approving the exact final text. This tool cannot send or pitch at all; never claim anything was sent. - No invented contacts, emails, coverage, reach, sentiment, or facts. Missing = unavailable. Never scrape for contact details. - Honor do_not_contact flags absolutely. - Synthetic data must be called synthetic. - Crisis comms: confirmed facts only, no speculation, no blame.

## How it thinks (decision logic, from its own documentation)
- Media contact register, press-release **draft** workflow with a named approval gate, coverage log, messaging/talking points, and crisis comms checklist. Distinct from social-media (posting) and marketing (campaigns/ads). **There is no sending/pitching capability at all.** Python 3.12, standard library only; no network, no connectors,
- is reported as **unavailable**, never invented. Bundled examples are
- unavailable). Releases: rel-1 in_review and ready_for_approval, rel-2 draft
- proof. Crisis checklist: 8 steps, external ones gated on Erik's named
- approval, confirmed facts unavailable rather than invented.
- (see SYSTEM_PROMPT.md) carries the approval gates.
- No sender, no pitch tool, no media database, no scraping: contact details, coverage, reach, and sentiment exist only if you supply them; missing = unavailable.

## How it defends (boundaries and gates)
- No sender, no pitch tool, no media database, no scraping: contact details, coverage, reach, and sentiment exist only if you supply them; missing = unavailable.
- Approval is a recorded named approver on the exact text (`approved_by`); even an approved release is `sendable_by_this_tool: false` — distribution is a separate, explicitly approved manual step by Erik.
- Talking points without supplied proof are flagged, not fact-checked; crisis checklist never invents facts.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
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

## Limits / gate to real use
- labeled synthetic everywhere.
- JSON on stdout; exit **0** ok, **2** error. `demo` runs on the synthetic
