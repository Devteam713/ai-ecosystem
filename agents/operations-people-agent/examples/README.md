# Examples — SYNTHETIC sample data

Every file in this directory is **synthetic, generated sample data**. They
are **not Erik's data**, not real inventory/vendors/employees/leave, and
not any real business's records. They exist so the demo and tests have
something to compute on; every number derived from them describes the
sample only. CSVs carry a `# SYNTHETIC` comment and JSON files a
`"synthetic": true` flag, so the tool labels them `synthetic_sample: true`
in its output.

- `synthetic_inventory.csv` — 5 SKUs: below-reorder, derived safety stock,
  annual-demand-only, out-of-stock, and one with almost nothing supplied
  (its metrics come back unavailable, honestly).
- `synthetic_vendors.csv` — 4 vendors, one missing fill rate (weights
  renormalize), one with no metrics (unranked).
- `synthetic_sop_template.json` / `synthetic_sop_runs.json` — onboarding
  template + two runs (one blocked/overdue task at the demo's as-of date).
- `synthetic_headcount.csv` — 7 planned hires across 3 departments.
- `synthetic_other_costs.csv` — software/facilities/insurance for org cost.
- `synthetic_calendar.json` — 7 sample employees, Operations min coverage
  3: Ana+Ben overlapping drops present to 2 on 2027-02-03/04 (conflicts).

Run: `python3 -m opspeople demo`
