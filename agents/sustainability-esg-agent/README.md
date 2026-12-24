# Sustainability / ESG Agent

Emissions inventory from **user-supplied activity × user-supplied
emission factor**, energy/water/waste tracking, goals progress, and a
generic ESG disclosure checklist — over JSON you supply. Python 3.12,
standard library only; no database, no connectors, no network.
Original code, no vendor branding.

**There are no built-in emission factors and no framework-compliance
claims.** Every factor must arrive in the input with a citation
(`factor_source`); a record missing its factor or citation is excluded
and named, never filled from memory. All emission figures are
**estimates** and labeled as such; scopes/categories are as the user
labelled them, not verified. The disclosure checklist is generic
topics with user-supplied status — not compliance with GRI, ISSB,
CSRD or any other framework, and nothing here is assured/audited. The
bundled example is labeled synthetic, and its factors are illustrative
placeholders, **not real emission factors**.

## Quick start

```bash
cd ~/workspace/sustainability-esg-agent
python3 -m esg demo                               # labeled synthetic
python3 -m esg emissions   path/to/esg.json
python3 -m esg resources   path/to/esg.json
python3 -m esg goals       path/to/esg.json
python3 -m esg disclosures path/to/esg.json
python3 -m esg report      path/to/esg.json            # Markdown
python3 -m esg report      path/to/esg.json --format json --out r.json
python3 -m unittest discover -s tests -v                        # 12 tests
```

JSON on stdout except `report` (Markdown by default). Exit codes: **0**
ok (unavailable in-band), **2** usage/input error. Secret-looking
fields in the input are refused — references only.

## Input format

```json
{"_label": "optional; propagated to output",
 "activity": [{"id": "ACT-1", "scope": "scope_1",
               "category": "stationary_combustion", "period": "2025",
               "activity_amount": 1000, "activity_unit": "litre",
               "factor": 2.5, "factor_unit": "kgCO2e per litre",
               "factor_source": "<citation for the factor you chose>"}],
 "resources": [{"id": "RES-1", "type": "energy", "amount": 50000,
                "unit": "kWh", "period": "2025"}],
 "goals": [{"id": "G-1", "name": "...", "metric": "tCO2e",
            "direction": "reduce", "baseline": 100, "target": 70,
            "target_date": "2030-12-31", "current": 85}],
 "disclosures": [{"topic": "governance", "status": "done",
                  "reference": "..."}]}
```

Emissions = `activity_amount × factor`, reported in kgCO2e (and tCO2e)
by scope/category/period, assuming the factor is kgCO2e per activity
unit as stated in `factor_unit`. If `activity_unit` doesn't appear in
`factor_unit`, the record is included but flagged with a
`unit_warning` — check units before quoting. Resources are summed only
within the same type+unit+period; **no unit conversion** is performed
or assumed. Goal progress = % of the baseline→target distance covered;
missing values or target = baseline → unavailable. Disclosure statuses:
done/in_progress/not_started/n/a; topics with no status supplied are
unavailable, unknown topics are named.

## Architecture

```
esg.json ─▶ core.py   load/validate, emissions inventory, resource
                      tracking, goals progress, disclosure checklist,
                      full_report + Markdown rendering
cli.py            argparse subcommands, exit-code contract
langchain_tools.py  4 tools over core (plain functions if
                    langchain_core is absent) + SYSTEM_PROMPT
learning.py       fleet learning feedback hook (see LEARNING.md)
```

## Demo (real run on labeled synthetic data, 2026-12-24)

`python3 -m esg demo` on `examples/synthetic_esg.json` (invented data,
placeholder factors): emissions estimate **27.5 tCO2e** from 3 of 4
records (ACT-3 excluded — no factor/citation; ACT-4 unit mismatch
warned); scope_1 7,500 kg, scope_2 20,000 kg; energy 62,000 kWh,
water 850 m3, waste 12.5 tonnes (one waste record excluded, missing
amount); goal G-1 at 50% progress, G-2/G-3 unavailable; disclosures
1/10 topics marked done.

## Honest limits

- Estimate quality depends entirely on the activity data and factors
  supplied; choosing defensible factors (and boundaries/scopes) is
  the user's job — the citation requirement makes that choice visible.
- No factor database, no unit conversion, no assurance, no framework
  mapping.
- Nothing connects to a utility/ESG platform; the gate to real
  numbers is Erik supplying real activity data with cited factors.

MIT licensed (see LICENSE).
