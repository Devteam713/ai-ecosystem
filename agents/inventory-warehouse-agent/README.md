# Inventory/Warehouse Agent

Physical stock truth over data **you supply** as JSON: SKU/bin
locations, stock movements (receipt/issue/transfer/adjustment),
cycle-count variance, reorder alerts, ABC classification, and
shrinkage. Python 3.12, standard library only; no network, no
connectors, nothing written to any warehouse system.

Distinct from the operations/ecommerce agents: no orders, listings, or
sales advice — what is where, what moved, and what counts say. Missing
unit cost/usage/reorder point makes that figure `unavailable` with a
reason, never invented; negative stock is flagged, never clamped.
Bundled examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/inventory-warehouse-agent
python3 -m inventory demo
python3 -m inventory stock inventory.json
python3 -m inventory counts inventory.json
python3 -m inventory reorder inventory.json
python3 -m inventory abc inventory.json [--a-pct 80 --b-pct 95]
python3 -m inventory shrinkage inventory.json
python3 -m inventory adjustment-plan inventory.json --approve --approved-by Erik
python3 -m unittest discover -s tests -v   # 12 tests
```

JSON on stdout; exit **0** ok (unavailable in-band), **2** usage/input
error (unknown SKU, bad movement type, same-bin transfer, …).

Input JSON: `{"items": [...], "movements": [...], "counts": [...]}`.
Item: `sku`, `name`, `bin`, `qty_on_hand` (starting qty at that bin),
`unit_cost`, `reorder_point`, `reorder_qty`, `annual_usage_units` /
`annual_usage_value`. Movement: `sku`, `type`, `qty` (> 0 except signed
adjustments), `bin` / `from_bin`+`to_bin` for transfers, `date`,
`reason`. Count: `sku`, `bin`, `counted_qty`, `date`. Stock = starting
quantities with movements applied in input order, per SKU and per bin.

## What it computes

- **Stock**: units and value by SKU/bin (value unavailable per SKU
  without unit cost; total labeled incomplete), negative locations
  flagged, missing bins named.
- **Cycle counts**: expected (computed) vs counted per bin, variance
  units/value, exact-match accuracy %.
- **Reorder**: alert at/below the user-supplied reorder point;
  suggested order qty only if `reorder_qty` was supplied — no EOQ
  invented. SKUs without a reorder point are named unavailable.
- **ABC**: by annual usage value (supplied directly, or usage units ×
  unit cost); A/B thresholds are parameters (defaults 80/95 cumulative
  %, item crossing a threshold stays in the higher class); SKUs without
  usage data are unclassified, named.
- **Shrinkage**: counted-less-than-expected shortage (units/value) plus
  already-recorded loss adjustments (reason shrinkage/damage/theft/
  loss/spoiled). Cause is not determined.

## Approval gate

`adjustment-plan` without `--approve` and a named `--approved-by`
returns `approval_required`. With approval it proposes adjustment
movements that would bring expected stock to counted quantities —
`applied: false`; applying them is Erik's step in his own system.

## Demo (real run; synthetic data)

`python3 -m inventory demo` — **invented SKUs/bins/movements/counts**.
5 SKUs, 6 bin locations (SKU-100 split A1/A9 by a transfer), **720
units** after 5 movements; stock value **$2,445** over the 4 costed
SKUs (SKU-400 has no unit cost → value unavailable, total incomplete).
Cycle counts: 5 lines, **2 exact, 40% accuracy**, total variance −5
units (SKU-100 A1 −2, SKU-300 −5, SKU-500 +2). Shrinkage: shortage
**−7 units / −$15**, overage +2 units / +$200, plus a recorded −5
damage adjustment. Reorder: **1 alert** (SKU-200 at 25 vs point 30,
suggested qty unavailable — none supplied); SKU-400 unavailable (no
reorder point). ABC on $16,400 classified usage value: **A=3, B=1**,
SKU-400 unclassified. Adjustment plan without approval:
`approval_required`, nothing applied.

## LangChain tools

`inventory/langchain_tools.py`: `inventory_stock`,
`inventory_cycle_counts`, `inventory_reorder`, `inventory_abc`,
`inventory_shrinkage`, `inventory_adjustment_plan` — JSON strings,
`@tool` when `langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` forbids invented costs/order quantities and gates
adjustments on Erik's explicit named approval.

## Honest limits / gates

- Expected stock is only as true as the supplied starting quantities
  and movement history; a missing movement looks exactly like
  shrinkage. Counts surface variance, they don't diagnose it.
- No lot/serial/expiry tracking, no barcode/RFID, no WMS/POS/ecommerce
  integration, no demand forecasting — reorder points and usage figures
  are user-supplied inputs, not predictions.
- Single JSON input, no database/locking/multi-user; a calculator over
  supplied stock data, not a system of record.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
