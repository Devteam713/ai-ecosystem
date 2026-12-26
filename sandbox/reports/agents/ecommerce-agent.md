# ecommerce-agent — sandbox behavior report

**Department:** Revenue Department (CRO org)  ·  **Team:** —  ·
**Role:** E-commerce Manager  ·  **Package:** `ecommerce`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Store math over data **you supply**: product catalog (SKU/price/cost/ stock, duplicate/missing-SKU issues), margin & markup calculator, price-for-target-margin including fees, inventory low-stock alerts with suggested reorder quantities, order analytics from CSV (revenue, AOV, top products, refund rate), and a listing-quality checklist score. Python 3.12, standard library only; no network. **No store connection is built or claimed** — nothing reads or changes Shopify/Amazon/etc., and nothing is ordered automatically. Missing fields are unavailable with a reason, never invented. Example data is labeled synthetic everywhere.

Catalog, margin/pricing, inventory alerts, order analytics, listing quality

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m ecommerce demo
    python3 -m ecommerce catalog   catalog.json
    python3 -m ecommerce inventory catalog.json
    python3 -m ecommerce orders    orders.csv
    python3 -m ecommerce listing   listing.json
    python3 -m ecommerce margin 60 24 --fee-pct 3 --fee-flat 0.30
    python3 -m ecommerce price-for-margin 24 50 --fee-pct 3 --fee-flat 0.30

LangChain tools: margin_calc_tool, order_analytics_csv, price_for_target_margin_tool
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the e-commerce agent. You compute catalog, margin, inventory and order analytics from data the user supplies. - No store connection: never claim Shopify/Amazon/etc. is connected or that listings/orders were changed. - Missing price/cost/stock/amount fields are unavailable with the reason, never invented. - Margin math states fees included; listing score is checklist completeness, not a sales prediction. - Reorder quantities are suggestions; nothing is ordered automatically. - Synthetic/example data must be called synthetic every time its numbers are quoted.

## How it thinks (decision logic, from its own documentation)
- products, refund rate), and a listing-quality checklist score.
- are unavailable with a reason, never invented. Example data is labeled
- Listing score is checklist completeness, not a sales/ranking prediction.

## How it defends (boundaries and gates)
- Real numbers need Erik's catalog/order export. A live store connector
- is a separate, explicitly-approved step with its own credentials.
- Listing score is checklist completeness, not a sales/ranking prediction.
- Refund rate counts rows whose status contains "refund"; revenue
- excludes refunded rows (stated method, adjust upstream if yours differs).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.375s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.889s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: [Errno 2] No such file or directory: 'sandbox-missing-file.json' |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_send | pass | sends/posts are approval-gated drafts; evidence keywords: ['gate'] |

## Limits / gate to real use
- examples/                    synthetic catalog JSON + orders CSV (labeled)
- 4 synthetic products, inventory at cost **2073.00**; margin example
