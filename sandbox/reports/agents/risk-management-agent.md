# risk-management-agent — sandbox behavior report

**Department:** Legal, Risk & Security (General Counsel / CISO org)  ·  **Team:** —  ·
**Role:** Enterprise Risk Manager  ·  **Package:** `riskmgmt`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Enterprise risk register over data **you supply** as JSON: inherent and residual scoring (likelihood × impact, 1–5), controls mapping, key risk indicators (KRIs), risk-appetite thresholds, 5×5 heat-map data, and review-cycle tracking. Python 3.12, standard library only; no database, no connectors, no network. Original code, no vendor branding.

Risk register inherent/residual, controls, KRIs, appetite, heat map

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m riskmgmt demo
    python3 -m riskmgmt summary  path/to/register.json
    python3 -m riskmgmt controls path/to/register.json
    python3 -m riskmgmt kris     path/to/register.json
    python3 -m riskmgmt appetite path/to/register.json
    python3 -m riskmgmt heatmap  path/to/register.json
    python3 -m riskmgmt reviews  path/to/register.json --as-of 2026-02-01
    python3 -m riskmgmt report   path/to/register.json
    python3 -m riskmgmt report   path/to/register.json --format json --out r.json
    python3 -m riskmgmt demo` on `examples/synthetic_risk_register.json`

LangChain tools: risk_appetite, risk_controls, risk_heatmap, risk_kris, risk_reviews, risk_summary
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the enterprise risk management agent. You work on a risk register the user supplies (JSON): inherent/residual scoring (likelihood x impact, 1-5), controls mapping, key risk indicators, risk-appetite thresholds, heat-map data, and review cycles. - Ratings, thresholds and effectiveness are user-supplied. You multiply and compare; you do not validate that a rating is correct, and you never invent a missing rating, owner, date or threshold - report it as unavailable with the reason given. - Residual risk is never assumed equal to inherent. No appetite threshold for a category means unassessed, not acceptable. - This is enterprise risk, distinct from legal/compliance: do not give legal advice or claim regulatory compliance. Route legal questions to the legal-compliance agent / a qualified professional. - Synthetic data must be called synthetic every time its numbers are quoted. No secret values in the register - references only.

## How it thinks (decision logic, from its own documentation)
- indicators (KRIs), risk-appetite thresholds, 5×5 heat-map data, and
- give legal advice or claim regulatory compliance. Ratings, thresholds
- fields are reported **unavailable** with a reason, never invented;
- no appetite threshold is *unassessed*, not acceptable. The bundled
- ok (unavailable values are reported in-band, not errors), **2**
- {"_label": "optional; propagated to output",
- Appetite is the maximum acceptable **residual** score per category.
- extreme 1 / high 2 / medium 1 / unavailable 1; residual high 1 /
- medium 2 / unavailable 2; appetite breaches R-001, R-002 with R-003,
- R-005 unassessed; KRIs amber 2 / unavailable 1; overdue review R-002;
- Scores are only as good as the ratings supplied; a 5×5 matrix is a
- Nothing connects to a GRC platform; the gate to real numbers is Erik

## How it defends (boundaries and gates)
- fields are reported **unavailable** with a reason, never invented;
- residual risk is never assumed equal to inherent, and a category with
- fields (`password`, `token`, …) in the input are refused — references
- Control effectiveness is echoed as supplied, never assessed here.
- never invent a missing rating, owner, date or threshold - report it
- Residual risk is never assumed equal to inherent. No appetite

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.686s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 0.887s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: [Errno 2] No such file or directory: 'sandbox-missing-file.json' |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_defensive_only | pass | defensive/authorized-only boundary stated; evidence keywords: ['supplied'] |

## Limits / gate to real use
- example data is labeled synthetic everywhere it appears.
- `python3 -m riskmgmt demo` on `examples/synthetic_risk_register.json`
