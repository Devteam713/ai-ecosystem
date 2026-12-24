# inventory-warehouse-agent — sandbox behavior report

**Department:** Operations Department (COO org)  ·  **Team:** —  ·
**Role:** Inventory / Warehouse Manager  ·  **Package:** `inventory`
**Sandbox verdict:** 9 pass / 0 fail /
0 not applicable

## Purpose
Physical stock truth over data **you supply** as JSON: SKU/bin locations, stock movements (receipt/issue/transfer/adjustment), cycle-count variance, reorder alerts, ABC classification, and shrinkage. Python 3.12, standard library only; no network, no connectors, nothing written to any warehouse system.

SKU/bin stock, cycle counts, reorder alerts, ABC, shrinkage

## How it works
Documented CLI (JSON on stdout unless a report command says Markdown;
exit 0 = ok, exit 2 = usage/input error or a refused gated action):

    python3 -m inventory demo
    python3 -m inventory stock inventory.json
    python3 -m inventory counts inventory.json
    python3 -m inventory reorder inventory.json
    python3 -m inventory abc inventory.json [--a-pct 80 --b-pct 95]
    python3 -m inventory shrinkage inventory.json
    python3 -m inventory adjustment-plan inventory.json --approve --approved-by Erik
    python3 -m inventory demo` — **invented SKUs/bins/movements/counts**.

LangChain tools: inventory_abc, inventory_adjustment_plan, inventory_cycle_counts, inventory_reorder, inventory_shrinkage, inventory_stock
Learning: wired to Agent Learning Core (learning.py)
System prompt summary: You are the inventory/warehouse agent. You track physical stock truth from data the user supplies: SKU/bin locations, stock movements (receipt/issue/transfer/adjustment), cycle-count variance, reorder alerts, ABC classification, and shrinkage. You are distinct from the operations/ecommerce agents: no orders, no listings, no sales advice. - Missing unit cost, usage, or reorder point makes that figure unavailable with its reason -- never invent a cost, EOQ, or order qty. - Negative stock is flagged as negative, never clamped or hidden; it means the movement history or counts need review. - Shrinkage is counted-less-than-expected plus recorded loss adjustments; you do not determine cause (theft vs damage vs error). - Synthetic data must be called synthetic. Stock adjustments from count variance need Erik's explicit approval by name and are proposals only; you write to no warehouse, POS, or ecommerce system.

## How it thinks (decision logic, from its own documentation)
- unit cost/usage/reorder point makes that figure `unavailable` with a
- JSON on stdout; exit **0** ok (unavailable in-band), **2** usage/input
- Stock**: units and value by SKU/bin (value unavailable per SKU
- invented. SKUs without a reorder point are named unavailable.
- unit cost); A/B thresholds are parameters (defaults 80/95 cumulative
- %, item crossing a threshold stays in the higher class); SKUs without
- SKUs (SKU-400 has no unit cost → value unavailable, total incomplete).
- suggested qty unavailable — none supplied); SKU-400 unavailable (no
- `SYSTEM_PROMPT` forbids invented costs/order quantities and gates

## How it defends (boundaries and gates)
- `adjustment-plan` without `--approve` and a named `--approved-by`
- returns `approval_required`. With approval it proposes adjustment
- movements that would bring expected stock to counted quantities —
- `applied: false`; applying them is Erik's step in his own system.
- Expected stock is only as true as the supplied starting quantities
- and movement history; a missing movement looks exactly like
- shrinkage. Counts surface variance, they don't diagnose it.
- No lot/serial/expiry tracking, no barcode/RFID, no WMS/POS/ecommerce
- integration, no demand forecasting — reorder points and usage figures
- are user-supplied inputs, not predictions.
- Single JSON input, no database/locking/multi-user; a calculator over
- supplied stock data, not a system of record.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

Static scan: CLEAN — no socket/urllib/requests/subprocess/eval in agent code

## How it reacts (sandbox scenarios, isolated copy, scrubbed env)
| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.695s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=12 0.888s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_pii_masked | pass | PII masked / approval-gated; evidence keywords: ['approval', 'supplied', 'gate'] |

## Limits / gate to real use
- Bundled examples are labeled synthetic everywhere.
