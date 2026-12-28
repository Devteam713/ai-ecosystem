# Logistics / Fulfillment Agent

**Shipment and fulfillment flow analysis: on-time delivery rate, late and in-transit-overdue shipments, carrier SLA rollups, transit days, and cost per unit over supplied shipment records.**

Distinct from inventory-warehouse-agent (SKU/bin stock, cycle counts, reorder): this agent tracks outbound shipment flow and carrier performance. It books no carrier, prints no label, and contacts no customer.

Coverage is reported first; every missing field is **unavailable**, never
invented. Python 3 standard library only; no database, no connectors, no
network.

## Hard boundary

Supplied shipment records only (regions, never customer names/addresses); never books, labels, reroutes, or messages anyone. Carrier actions are approval-gated drafts. Approval-gated: recommends/drafts only; Erik approves
before any change, send, spend, or enforcement. Secret-shaped values
refused, never echoed; missing data is unavailable, never invented.

The gate to real numbers is explicit: **Erik supplies shipment records (JSON `{"shipments": [...]}`) exported from his own fulfillment system, region-level only.** The bundled
example data is labeled synthetic everywhere it appears and is not
Erik's data.

## Quick start

```bash
cd ~/workspace/logistics-fulfillment-agent
python3 -m logistics_fulfillment demo
python3 -m logistics_fulfillment analyze examples/synthetic.json --as-of 2026-12-27
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit codes: **0** ok (unavailable reported in-band),
**2** usage/input error with a clean `error: ...` on stderr. Secret-shaped
arguments are refused before parsing and never echoed.

## Decision rules

- **On-time:** delivered_date <= promised_date; delivered without a promised date is unavailable for on-time, never counted on time.
- **In-transit overdue:** status in transit and promised_date before `--as-of` with no delivered date.
- **Carrier rollup:** shipments, delivered, on-time % (of delivered with promised dates), mean transit days (shipped to delivered) per supplied carrier label.
- **Cost per unit** = cost / units when both supplied and units > 0; otherwise unavailable.
- **Priority:** late delivered 40 + in-transit overdue days x 5 + cost-per-unit outlier flag when over 2x the supplied median.
- Duplicate ids are skipped and counted; secret-shaped rows are refused
  by category only.

## Honest limits

- Analyzes supplied shipment records only; it cannot track packages, verify carrier scans, or confirm delivery.
- Carrier comparisons are only as fair as the supplied mix of regions/services; denominators are always shown.
- No persistence, notifications, or ticketing: file in, JSON out.

## Learning

Wired to the Agent Learning Core pattern: see `LEARNING.md`.
`python3 learning.py "<task>" success|fail|partial [feedback -1..1]`
records outcomes (feedback-driven adaptation, not ML training).

MIT licensed. Original code, no vendor branding, no secrets.
