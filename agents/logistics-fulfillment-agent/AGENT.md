# Logistics / Fulfillment Agent — AGENT.md

**Agent:** `logistics-fulfillment-agent`
**Role:** Logistics & Fulfillment Manager
**Department:** Operations Department
**Data source:** supplied JSON file only (no connectors, no network)

## Its job — what this agent is supposed to do

**Shipment and fulfillment flow analysis: on-time delivery rate, late and in-transit-overdue shipments, carrier SLA rollups, transit days, and cost per unit over supplied shipment records.**

Distinct from inventory-warehouse-agent (SKU/bin stock, cycle counts, reorder): this agent tracks outbound shipment flow and carrier performance. It books no carrier, prints no label, and contacts no customer.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network. Supplied shipment records only (regions, never customer names/addresses); never books, labels, reroutes, or messages anyone. Carrier actions are approval-gated drafts. Approval-gated: recommends/drafts only; Erik
approves before any change, send, spend, or enforcement. Secret-shaped
values refused, never echoed; missing data is unavailable, never invented.

## How it works

```bash
cd ~/workspace/logistics-fulfillment-agent
python3 -m logistics_fulfillment demo
python3 -m logistics_fulfillment analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

LangChain tools: `analyze_logistics_fulfillment`, `logistics_fulfillment_priority_queue`, `logistics_fulfillment_summary`.

JSON on stdout. Exit codes: **0** ok (unavailable items reported in-band,
not errors), **2** usage/input error with a clean `error: ...` on stderr.
Secret-shaped arguments are refused before parsing and never echoed.

## How it thinks (decision rules)

- **On-time:** delivered_date <= promised_date; delivered without a promised date is unavailable for on-time, never counted on time.
- **In-transit overdue:** status in transit and promised_date before `--as-of` with no delivered date.
- **Carrier rollup:** shipments, delivered, on-time % (of delivered with promised dates), mean transit days (shipped to delivered) per supplied carrier label.
- **Cost per unit** = cost / units when both supplied and units > 0; otherwise unavailable.
- **Priority:** late delivered 40 + in-transit overdue days x 5 + cost-per-unit outlier flag when over 2x the supplied median.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only, never echoed.

## What it must never do — defenses, boundaries, gates

- Never book, label, reroute, or cancel a shipment, and never message a customer or carrier; analysis and drafts only.
- Never ingest or echo customer names or street addresses; region-level supplied data only, PII masked by exclusion.
- Analyze operator-supplied files only; connect to nothing, change nothing.
- Secret-shaped values (in files or argv) are refused and never echoed;
  only the pattern category is reported.
- Fail-closed: missing data is unavailable, never invented or assumed
  safe/passing.
- Every recommendation is approval-gated: Erik approves the exact action
  before anything is applied, sent, spent, merged, blocked, or enforced,
  and that action happens outside this agent.

## When to hand off

- **To teammates / fleet:** `inventory-warehouse-agent` for stock/reorder, `ecommerce-agent` for order analytics, `customer-support-agent` for customer-facing delivery issues (approval-gated).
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

- Analyzes supplied shipment records only; it cannot track packages, verify carrier scans, or confirm delivery.
- Carrier comparisons are only as fair as the supplied mix of regions/services; denominators are always shown.
- No persistence, notifications, or ticketing: file in, JSON out.
- **Gate to real numbers:** Erik supplies shipment records (JSON `{"shipments": [...]}`) exported from his own fulfillment system, region-level only.
- Bundled demo/example data is synthetic and labeled; missing data is
  `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
