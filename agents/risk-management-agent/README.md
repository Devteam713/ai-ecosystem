# Enterprise Risk Management Agent

Enterprise risk register over data **you supply** as JSON: inherent and
residual scoring (likelihood × impact, 1–5), controls mapping, key risk
indicators (KRIs), risk-appetite thresholds, 5×5 heat-map data, and
review-cycle tracking. Python 3.12, standard library only; no database,
no connectors, no network. Original code, no vendor branding.

This is **enterprise risk, distinct from legal/compliance**: it does not
give legal advice or claim regulatory compliance. Ratings, thresholds
and control effectiveness are user-supplied — this multiplies and
compares them, it does not validate that a rating is right. Missing
fields are reported **unavailable** with a reason, never invented;
residual risk is never assumed equal to inherent, and a category with
no appetite threshold is *unassessed*, not acceptable. The bundled
example data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/risk-management-agent
python3 -m riskmgmt demo                          # labeled synthetic sample
python3 -m riskmgmt summary  path/to/register.json
python3 -m riskmgmt controls path/to/register.json
python3 -m riskmgmt kris     path/to/register.json
python3 -m riskmgmt appetite path/to/register.json
python3 -m riskmgmt heatmap  path/to/register.json
python3 -m riskmgmt reviews  path/to/register.json --as-of 2026-02-01
python3 -m riskmgmt report   path/to/register.json            # Markdown
python3 -m riskmgmt report   path/to/register.json --format json --out r.json
python3 -m unittest discover -s tests -v                       # 13 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable values are reported in-band, not errors), **2**
usage/input error with a clean `error: ...` on stderr. Secret-looking
fields (`password`, `token`, …) in the input are refused — references
only.

## Input format

```json
{"_label": "optional; propagated to output",
 "appetite": {"operational": 9},
 "risks": [{"id": "R-001", "title": "...", "category": "operational",
            "owner": "...", "status": "open",
            "likelihood": 4, "impact": 5,
            "residual_likelihood": 2, "residual_impact": 5,
            "control_ids": ["C-001"],
            "last_review": "2026-01-01", "review_interval_days": 90}],
 "controls": [{"id": "C-001", "name": "...", "type": "preventive",
               "owner": "...", "effectiveness": "partial"}],
 "kris": [{"id": "KRI-1", "name": "...", "risk_id": "R-001", "value": 7,
           "unit": "count", "amber": 4, "red": 8,
           "direction": "higher_worse"}]}
```

Bands: 1–4 low, 5–9 medium, 10–16 high, 17–25 extreme. KRI direction
`lower_worse` inverts the amber/red comparison (e.g. weeks of runway).
Appetite is the maximum acceptable **residual** score per category.

## Architecture

```
register.json ─▶ core.py   load/validate, scoring, controls mapping,
                           KRIs, appetite, heat map, review cycles,
                           full_report + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  6 tools over core (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py       fleet learning feedback hook (see LEARNING.md)
```

## Demo (real run on labeled synthetic data, 2026-12-24)

`python3 -m riskmgmt demo` on `examples/synthetic_risk_register.json`
(invented data, as-of 2026-02-01): 5 risks; inherent bands
extreme 1 / high 2 / medium 1 / unavailable 1; residual high 1 /
medium 2 / unavailable 2; appetite breaches R-001, R-002 with R-003,
R-005 unassessed; KRIs amber 2 / unavailable 1; overdue review R-002;
orphan control C-005 and unknown control ref C-999 flagged.

## Honest limits

- Scores are only as good as the ratings supplied; a 5×5 matrix is a
  prioritisation aid, not a probability or a loss estimate.
- Control effectiveness is echoed as supplied, never assessed here.
- No Monte Carlo, no financial quantification, no regulatory mapping —
  by design; that belongs to finance/legal tooling.
- Nothing connects to a GRC platform; the gate to real numbers is Erik
  supplying a real register JSON.

MIT licensed (see LICENSE).
