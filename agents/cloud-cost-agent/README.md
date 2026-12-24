# Cloud Cost Agent

Analysis of a **supplied billing CSV**: totals by service/account/tag,
waste heuristics, budget alerts, month-over-month variance, unit cost.
Python 3.12, standard library only; no cloud/billing APIs, no credentials.

**Safety invariant: this agent executes NO infrastructure changes.** It
never resizes, deletes, or purchases anything. Waste flags are labeled
heuristics over supplied utilization figures, not provider findings.
Missing budgets/units/utilization/months are **unavailable**, never invented.
The bundled example is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/cloud-cost-agent
python3 -m cloudcost demo
python3 -m cloudcost analyze billing.csv --budget compute:500,total:1000 --units 2500 --unit-name order
python3 -m cloudcost waste billing.csv
python3 -m cloudcost variance billing.csv
python3 -m unittest discover -s tests -v   # 11 tests
```

CSV columns: `date,service,account,tag,cost[,resource,utilization_pct]`.
JSON on stdout. Exit **0** ok (alerts/flags reported, not errors),
**2** usage/input error (incl. secret-shaped input, refused un-echoed).

## Features and limits

- **Grouping**: total + by service/account/tag (empty tag = `untagged`).
- **Waste heuristics (labeled)**: idle = utilization <5% while costing
  money; oversized candidate = <20%; untagged spend. Rows without
  utilization are counted separately, never assumed idle. Verify workload
  before changing anything — low average utilization can hide peaks.
- **Budget alerts**: per scope (`total` or a service) per month present;
  `warning` ≥80%, `over` >100%. No budgets supplied = unavailable.
- **Month-over-month**: total variance + latest-pair delta per service.
  Fewer than 2 months = unavailable.
- **Unit cost**: total ÷ supplied units (orders/users/requests).
  No unit count = unavailable.

## LangChain tools

`cloudcost/langchain_tools.py`: `analyze_billing`, `waste_report`,
`variance_report` — JSON strings, `@tool`-wrapped when `langchain_core`
is importable, plain functions otherwise. `SYSTEM_PROMPT` (also
`SYSTEM_PROMPT.md`) forbids infra changes and requires heuristic/synthetic
labeling.

## Demo (real run on labeled synthetic data)

`python3 -m cloudcost demo` on `examples/synthetic_billing.csv` —
**generated sample data, not Erik's or any real account's records**:

- 9 rows, total **1785.0** (Nov 750.0 → Dec 1035.0, **+285.0 / +38.0%**)
- By service: compute 1300.0, database 315.0, storage 170.0; untagged 315.0
- Waste heuristics: idle 240.0, oversized candidate 200.0, untagged 315.0;
  2 rows without utilization
- Budgets (compute:500, total:1000): compute Dec **over** (780.0);
  total Nov ok at 75.0%
- Unit cost at 2500 synthetic orders: **0.714/order**

## Honest limits / gates

- **Real data gate:** Erik exports a billing CSV from his provider; no
  billing connector is built or claimed. Currency is whatever the CSV uses.
- Utilization is only as good as the supplied figure; heuristics are
  starting points for human review, not savings guarantees.
- Single-file analysis; no forecasting, reservations, or discount modeling.

## License

MIT — see LICENSE.
