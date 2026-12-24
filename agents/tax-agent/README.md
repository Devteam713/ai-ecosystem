# Tax Agent

Income/deduction **tracking**, quarterly **estimates from rate
assumptions you supply**, document-checklist state, and a deadline
calendar over records you provide (CSV/JSON). Python 3.12, standard
library only; no network, no connectors.

**Planning/tracking only — this is NOT tax advice and NOT filing.** No
tax rates, brackets or eligibility rules are built in. An estimate
without your explicit `--rate` assumption returns `unavailable`. Every
estimate output carries the disclaimer and echoes its assumptions.
Missing/bad rows are counted and named, never guessed. Bundled examples
are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/tax-agent
python3 -m taxagent demo
python3 -m taxagent track records.csv        # date,type,category,amount[,description]
python3 -m taxagent estimate --income 60000 --deductions 8000 --rate 20 --paid 3000 --quarters-remaining 2
python3 -m taxagent checklist docs.json      # {"items":[{"name":"W-2","status":"done"}]}
python3 -m taxagent deadlines --year 2026 [--as-of 2026-01-01] [--user-file extra.json]
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok (unavailable in-band), **2** input error.

## What it computes

- **Track**: totals by type (income/deduction/expense) and by
  `type:category`, net, date range, skipped rows with reasons. Whether
  anything is actually deductible is **not** determined here.
- **Estimate**: taxable base = max(income − deductions, 0); estimated
  tax = base × your rate %; remaining after payments; per-quarter
  remaining. Labeled estimate with disclaimer, always.
- **Checklist**: done/pending/missing counts, % done, named gaps.
- **Deadlines**: standard quarterly estimated-tax dates (Apr 15, Jun 15,
  Sep 15, Jan 15) labeled **verify** — weekend/holiday shifts,
  extensions and state dates are not computed — merged with your own
  supplied dates, with days-until from `--as-of`.

## Demo (real run on labeled synthetic data)

`python3 -m taxagent demo` — **invented records**. Rerun 2026-12-24:
income **15,000**, deductions **1,200**, expenses **800**, 1 bad row
skipped and named; estimate at a user-supplied 20% rate assumption →
**2,600** estimated tax, **1,000**/quarter remaining after 600 paid
(labeled estimate, not tax advice); checklist **50%** done, "Mileage
log" missing; 2026 quarterly dates Apr 15 / Jun 15 / Sep 15 / Jan 15,
labeled verify.

## LangChain tools

`taxagent/langchain_tools.py`: `track_records`, `estimate_quarterly`,
`deadline_calendar` — JSON strings, `@tool` when `langchain_core` is
importable, plain functions otherwise. `SYSTEM_PROMPT` bans presenting
rates/eligibility as fact and requires Erik's explicit approval before
anything is filed, paid or sent anywhere.

## Honest limits / gates

- No filing, payment, e-file, preparer or IRS/state integration — those
  are separate, explicitly-approved steps, and filing itself is Erik's
  (or his preparer's) action.
- Single effective-rate estimate only; no brackets, credits, AMT,
  self-employment tax or state tax modelling — by design, so nothing
  looks more authoritative than it is.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
