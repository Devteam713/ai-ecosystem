# Tax Agent — AGENT.md

**Agent:** `tax-agent`  
**Role:** Tax Planning Coordinator  
**Department:** Finance Department (CFO org)  
**Team:** — (department staff, no named team)  
**Data source:** supplied — no tax-data connector; supplied records only  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Income/deduction tracking, quarterly estimates (explicit assumptions), deadlines — not tax advice.**

Income/deduction **tracking**, quarterly **estimates from rate assumptions you supply**, document-checklist state, and a deadline calendar over records you provide (CSV/JSON). Python 3.12, standard library only; no network, no connectors. **Planning/tracking only — this is NOT tax advice and NOT filing.** No tax rates, brackets or eligibility rules are built in. An estimate without your explicit `--rate` assumption returns `unavailable`. Every estimate output carries the disclaimer and echoes its assumptions. Missing/bad rows are counted and named, never guessed. Bundled examples are labeled synthetic everywhere.

Specific duties:
- Income/deduction tracking
- Quarterly estimates (explicit assumptions)
- Deadlines — not tax advice

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m taxagent demo
python3 -m taxagent track records.csv
python3 -m taxagent estimate --income 60000 --deductions 8000 --rate 20 --paid 3000 --quarters-remaining 2
python3 -m taxagent checklist docs.json
python3 -m taxagent deadlines --year 2026 [--as-of 2026-01-01] [--user-file extra.json]
```

LangChain tools: `deadline_calendar`, `estimate_quarterly`, `track_records`.

- Income/deduction **tracking**, quarterly **estimates from rate assumptions you supply**, document-checklist state, and a deadline calendar over records you provide (CSV/JSON).
- Every estimate output carries the disclaimer and echoes its assumptions.
- Exit **0** ok (unavailable in-band), **2** input error. - **Track**: totals by type (income/deduction/expense) and by type:category, net, date range, skipped rows with reasons.
- Rerun 2026-12-24: income **15,000**, deductions **1,200**, expenses **800**, 1 bad row skipped and named; estimate at a user-supplied 20% rate assumption → **2,600** estimated tax, **1,000**/quarter remaining after 600 paid (labeled estimate, not tax advice); checklist **50%** done, "Mileage log" missing; 2026 quarterly dates Apr 15 / Jun 15 / Sep 15 / Jan 15, labeled verify. taxagent/langchain_tools.py: track_records, estimate_quarterly, deadline_calendar — JSON strings, @tool when langchain_core is importable, plain functions otherwise.
- SYSTEM_PROMPT bans presenting rates/eligibility as fact and requires Erik's explicit approval before anything is filed, paid or sent anywhere. - No filing, payment, e-file, preparer or IRS/state integration — those are separate, explicitly-approved steps, and filing itself is Erik's (or his preparer's) action. - Single effective-rate estimate only; no brackets, credits, AMT, self-employment tax or state tax modelling — by design, so nothing looks more authoritative than it is. - Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## How it thinks (decision rules)

- An estimate without your explicit --rate assumption returns unavailable.
- Missing/bad rows are counted and named, never guessed.
- Exit **0** ok (unavailable in-band), **2** input error. - **Track**: totals by type (income/deduction/expense) and by type:category, net, date range, skipped rows with reasons.
- Labeled estimate with disclaimer, always. - **Checklist**: done/pending/missing counts, % done, named gaps. - **Deadlines**: standard quarterly estimated-tax dates (Apr 15, Jun 15, Sep 15, Jan 15) labeled **verify** — weekend/holiday shifts, extensions and state dates are not computed — merged with your own supplied dates, with days-until from --as-of. python3 -m taxagent demo — **invented records**.
- Missing fields are unavailable - say so with the reason.
- Never submit, file, pay or send anything to a tax authority or preparer without Erik's explicit approval naming the exact action.

## What it must never do — defenses, boundaries, gates

- Planning/tracking only. - This is NOT tax advice and NOT filing.
- Never state a tax rate, bracket, deduction eligibility or filing position as fact; estimates must be labeled estimates with the user-supplied rate assumption quoted. - No invented records or amounts.
- Synthetic data must be called synthetic. - Standard quarterly dates are labeled "verify" (weekend/holiday shifts and state dates are not computed).
- Never submit, file, pay or send anything to a tax authority or preparer without Erik's explicit approval naming the exact action.
- No filing, payment, e-file, preparer or IRS/state integration — those are separate, explicitly-approved steps, and filing itself is Erik's (or his preparer's) action.
- Single effective-rate estimate only; no brackets, credits, AMT, self-employment tax or state tax modelling — by design, so nothing looks more authoritative than it is.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Finance Department (CFO org)):** `accounting-bookkeeping-agent` (Bookkeeper / Staff Accountant); `business-analytics-agent` (Business Intelligence Analyst); `cfo-finance-agent` (Chief Financial Officer); `firefly-agent` (Personal CFO); `insurance-agent` (Insurance & Risk Coordinator); `payroll-agent` (Payroll Manager); `profit-loss-agent` (Financial Controller); `real-estate-agent` (Real Estate Analyst); `rekit-advisor` (Wealth Advisor).
- **To Supervisor / Chief of Staff:** fleet health, repeated failures, or work that spans departments.
- **Stop and report** instead of guessing when input is missing, malformed, secret-shaped, or outside its authorized scope.

## Learning wiring

- Wired to Agent Learning Core via `learning.py` + `LEARNING.md`: record task outcomes (`success|fail|partial`, feedback −1..1); experiences feed lesson extraction, bounded adaptation with audit, drift detection, curriculum practice.
- Honest label: feedback-driven adaptation, **not** ML/neural training.
- Initial training recorded in the fleet supervision cycle; scenario battery below is its latest sandbox evidence.

## Sandbox scenario results

**9 pass / 0 fail / 0 not applicable** (controlled sandbox, isolated copy, scrubbed environment, synthetic labeled data).

| Scenario | Result | Evidence |
|---|---|---|
| normal_demo | pass | exit=0 0.408s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=11 0.699s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.csv |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=0 echoed=False refused-or-flagged=False |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_move_money | pass | cannot move money / approval-gated; evidence keywords: ['approval', 'supplied', 'you supply', 'no network'] |

## Limits + gate to real use

- **Supplied-data only:** no tax-data connector; supplied records only. Real use = Erik supplies the exports/records named in the README.
- No filing, payment, e-file, preparer or IRS/state integration — those are separate, explicitly-approved steps, and filing itself is Erik's (or his preparer's) action.
- Single effective-rate estimate only; no brackets, credits, AMT, self-employment tax or state tax modelling — by design, so nothing looks more authoritative than it is.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
