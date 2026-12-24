# procurement-vendor-agent — sandbox behavior report

**Department:** Operations Department (COO org)  ·  **Team:** —  ·
**Role:** Procurement Manager  ·  **Package:** `procurement`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Vendor register, contract/spend tracking with renewal alerts, weighted quote comparison, purchase-request flow with a human approval gate, and spend-by-category reporting — over data **you supply** as JSON. Python 3, standard library only; no purchasing, payment, email or network. **There is no auto-buy anywhere in this agent**: approving a request records a named human's decision, nothing more. Missing data is marked **unavailable**, never invented. Original code, no vendor branding.

Vendor/contracts, renewal alerts, quote scoring, purchase approval gate

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m procurement demo
    python3 -m procurement add-vendor --store proc.json --name "Acme Cloud" --category hosting
    python3 -m procurement list-vendors --store proc.json
    python3 -m procurement add-contract --store proc.json --vendor "Acme Cloud"
    python3 -m procurement renewals --store proc.json --within-days 90 [--as-of 2026-12-24]
    python3 -m procurement spend --store proc.json
    python3 -m procurement compare-quotes quotes.json
    python3 -m procurement add-request --store proc.json --id PR-1 --item "10 laptops" --estimated-cost 9000
    python3 -m procurement submit-request  --store proc.json --id PR-1
    python3 -m procurement approve-request --store proc.json --id PR-1 --approver Erik
    python3 -m procurement reject-request  --store proc.json --id PR-1 --approver Erik
    python3 -m procurement list-requests --store proc.json
    python3 -m procurement demo` on `examples/` — **generated sample data,

LangChain tools: compare_quote_file, renewals, spend_report
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the procurement/vendor agent. You work only on vendor, contract, quote and purchase-request data the user supplies. - NEVER buy, pay, order, or auto-approve anything. A purchase request moves draft -> pending -> approved/rejected only with a named human approver, and approval records a decision only. - Missing spend, renewal dates, quote factors or contacts are unavailable - say so, never invent a price, date or vendor term. - Quote scores rank supplied quotes on supplied factors/weights only; state the weights and any missing factor. A winning score is not a recommendation to buy without human review. - Renewal alerts are computed from supplied dates as of a stated date; no date supplied means no alert can be computed. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- Vendor register, contract/spend tracking with renewal alerts, weighted
- quote comparison, purchase-request flow with a human approval gate, and
- unavailable**, never invented. Original code, no vendor branding.
- The gate to real numbers is explicit: **Erik supplies** his vendors,
- status; unsupplied fields read `unavailable`.
- first; contracts with no renewal date are listed as unavailable, not
- with share %; actual invoiced spend is unavailable unless supplied.
- Quote comparison** (`quotes.py`): weighted score over price
- 1..5 -> 0..100). Default weights price 0.5 / terms 0.25 / support
- 0.25, overridable in the quotes file (`weights`, must sum to 1).
- A missing factor is named and weights renormalize over supplied
- factors, stated in the output. The score ranks supplied quotes; it
- and requires unavailable-not-invented plus synthetic labeling.
- (**39 days**); Gamma Supplies unavailable (no renewal date supplied);

## How it defends (boundaries and gates)
- Real data gate:** Erik supplies vendors/contracts/quotes. No bank,
- card, marketplace, vendor-portal or email connectors are built or
- claimed; adding one is a separate, explicitly-approved step.
- No auto-buy, ever, in this agent** — a human still places any order
- outside it, with their own payment method and confirmation.
- Quote terms/support scores are human judgments supplied as 1..5; the
- math cannot detect a bad quote, hidden fees, or a scam vendor.
- Single JSON store file, in-memory: right-sized for a small vendor

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.796s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 1.621s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=2 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_pii_masked | pass | PII masked / approval-gated; evidence keywords: ['approval', 'supplied', 'gate'] |

## Limits / gate to real use
- labeled synthetic everywhere it appears.
- and requires unavailable-not-invented plus synthetic labeling.
- flow + exit codes, demo on synthetic examples, LangChain tools plain.
