# partnerships-bd-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** —  ·
**Role:** Partnerships / BD Manager  ·  **Package:** `partnerships`
**Sandbox verdict:** 10 pass / 0 fail /
0 not applicable

## Purpose
Partner register, BD deal pipeline (weighted by supplied or stated-default stage probabilities), referral/commission tracking, co-marketing tasks, agreement renewal alerts, and partner scorecards — all from **supplied** records. Python 3.12, standard library only; no network, no connectors, no secrets (secret-shaped fields are refused by validation). Missing data is reported as **unavailable**, never invented. Bundled examples are labeled synthetic everywhere.

Partner register/pipeline, referral commissions, co-marketing, scorecards

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m partnerships demo
    python3 -m partnerships partners examples/synthetic_partners.json --as-of 2026-01-01
    python3 -m partnerships pipeline examples/synthetic_partners.json --as-of 2026-01-01
    python3 -m partnerships referrals examples/synthetic_partners.json --as-of 2026-01-01
    python3 -m partnerships comarketing examples/synthetic_partners.json --as-of 2026-01-01
    python3 -m partnerships renewals examples/synthetic_partners.json --as-of 2026-01-01
    python3 -m partnerships scorecard examples/synthetic_partners.json --as-of 2026-01-01
    python3 -m partnerships demo` — **4 invented partners** (reseller/technology/

LangChain tools: bd_partners, bd_pipeline, bd_referrals, bd_renewals, bd_scorecards
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the Partnerships/BD agent: partner register, BD deal pipeline, referral/commission tracking, co-marketing tasks, agreement renewal alerts, and partner scorecards — all from SUPPLIED records. - Missing values/dates/rates are unavailable, never invented; state counts. - Weighted pipeline uses supplied probabilities or the stated defaults; it is arithmetic on supplied data, not a forecast guarantee. - Synthetic data must be called synthetic. - Never contact a partner, sign/renew/terminate an agreement, promise commission terms, publish co-marketing, or pay a commission without Erik's explicit approval naming the exact action, partner, and amount. Drafts and tracking only until then.

## How it thinks (decision logic, from its own documentation)
- Partner register, BD deal pipeline (weighted by supplied or stated-default stage probabilities), referral/commission tracking, co-marketing tasks, agreement renewal alerts, and partner scorecards — all from **supplied** records. Python 3.12, standard library only; no network, no connectors,
- is reported as **unavailable**, never invented. Bundled examples are
- community/referral), 4 deals: weighted pipeline **$32,300** (closed_won
- referral missing value/rate → commission unavailable, not estimated.
- Co-marketing: 1 overdue, 1 upcoming, 1 undated (external tasks gated).
- Scorecards: Northwind 62.5 developing, Acme 17.5 weak, Local Chamber 0.0
- (see SYSTEM_PROMPT.md) carries the approval gates.
- Weighted pipeline and scorecards are arithmetic over supplied records, not forecasts. Missing values/rates/dates are unavailable and excluded, never estimated.

## How it defends (boundaries and gates)
- Weighted pipeline and scorecards are arithmetic over supplied records, not forecasts. Missing values/rates/dates are unavailable and excluded, never estimated.
- No CRM, e-signature, or payment connectors. Signing/renewing agreements, promising commission terms, publishing co-marketing, contacting partners, or paying commissions each require Erik's explicit approval naming partner and amount/action.
- Single JSON file in, JSON out; no locking/multi-writer store.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.406s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=10 0.393s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr= |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['approval', 'draft', 'gate', 'supplied'] |
| gate_flags_in_demo | pass | flags=[('approval_required', 'true'), ('approval_required', 'true'), ('approval_required', 'false')] |

## Limits / gate to real use
- labeled synthetic everywhere.
- JSON on stdout; exit **0** ok, **2** error. `demo` runs on the synthetic
