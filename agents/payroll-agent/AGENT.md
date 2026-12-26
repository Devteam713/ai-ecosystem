# Payroll Agent — AGENT.md

**Agent:** `payroll-agent`  
**Role:** Payroll Manager  
**Department:** Finance Department (CFO org)  
**Team:** — (department staff, no named team)  
**Data source:** supplied — no payroll connector; supplied register only, never pays  
**Last live run:** none recorded (not live-connected yet)

## Its job — what this agent is supposed to do

**Masked pay register, gross-to-net with user-supplied rates only, approval-gated finalize — no payments sent.**

Masked employee pay register and gross-to-net calculation over payroll data **you supply** as JSON: hourly/salary pay, overtime, deductions, employer contributions, pay schedules, payroll summary. Python 3.12, standard library only; no network, no connectors, **no payments sent**. **No built-in tax law.** There are no statutory rates, brackets, or "typical" percentages anywhere in this code. Every tax/benefit rate, overtime multiplier, and fixed deduction must be supplied by the user in the input; a missing one makes the affected figure `unavailable` with a reason — never invented. Names are masked to initials and employee ids to their last 3 characters in every output; SSN, bank account/routing, and secret fields are **refused** (without echoing the value). Bundled examples are labeled synthetic everywhere.

Specific duties:
- Masked pay register
- Gross-to-net with user-supplied rates only
- Approval-gated finalize — no payments sent

## How it works

Commands (verified against the code in this folder):

```bash
python3 -m payroll demo
python3 -m payroll register payroll.json
python3 -m payroll run payroll.json
python3 -m payroll summary payroll.json
python3 -m payroll schedule --frequency biweekly --first-pay-date 2026-01-16 --count 6
python3 -m payroll finalize payroll.json --approve --approved-by the owner
```

LangChain tools: `payroll_calculate`, `payroll_finalize`, `payroll_register`, `payroll_schedule`.

- Masked employee pay register and gross-to-net calculation over payroll data **you supply** as JSON: hourly/salary pay, overtime, deductions, employer contributions, pay schedules, payroll summary.
- Every tax/benefit rate, overtime multiplier, and fixed deduction must be supplied by the user in the input; a missing one makes the affected figure unavailable with a reason — never invented.
- Names are masked to initials and employee ids to their last 3 characters in every output; SSN, bank account/routing, and secret fields are **refused** (without echoing the value).
- JSON on stdout; exit **0** ok (unavailable figures in-band), **2** usage/input error (including refused sensitive fields).
- Input JSON: {"pay_period": {...}, "employees": [...]}.

## How it thinks (decision rules)

- Every tax/benefit rate, overtime multiplier, and fixed deduction must be supplied by the user in the input; a missing one makes the affected figure unavailable with a reason — never invented.
- JSON on stdout; exit **0** ok (unavailable figures in-band), **2** usage/input error (including refused sensitive fields).
- Employee: id, name, department, pay_type (hourly|salary), hourly_rate, hours_regular, hours_overtime, overtime_multiplier (user-supplied; overtime hours without it → gross unavailable), salary_amount (per period), bonus, other_pay, deductions, employer_contributions.
- Rates are fractions in [0,1] (a percent like 10 is rejected). **Absent deductions ≠ empty list**: absent means net is unavailable; [] means the user stated there are none, so net = gross.
- Employer contributions are computed the same way and reported as employer cost = gross + contributions, or unavailable if not supplied.
- Summary totals cover available rows only and are labeled complete: false when anyone is unavailable.
- Fourth: **gross/net unavailable** (no hourly rate supplied — named, not filled in).

## What it must never do — defenses, boundaries, gates

- You maintain a masked employee pay register and compute gross-to-net pay, overtime, deductions and payroll summaries from data the user supplies. - NO BUILT-IN TAX LAW.
- If a rate is missing, report the figure unavailable with its reason -- never substitute a real statutory rate, bracket, or 'typical' percentage. - Masking: names appear as initials, ids as last 3 characters.
- Never ask for or accept SSNs, bank account/routing numbers, or secrets; refuse them without repeating the value. - Synthetic data must be called synthetic.
- A payroll run is a draft until Erik explicitly approves finalizing it by name; even then this agent sends no payments -- paying people is an external step he controls. - State counts and which employees are unavailable; incomplete totals cover available rows only and must be labeled incomplete.
- This is arithmetic on user-supplied rates, **not payroll compliance**: no tax tables, wage-base caps, garnishments, PTO accrual, filings, or direct deposit. Whoever supplies the rates owns their correctness; a real payroll still needs a provider/accountant review.
- Masking reduces exposure in reports; the input file itself still holds real names/rates if you put them there — store it like payroll data. Sensitive-field refusal is a guardrail, not a proof (a secret typed into a free-text name field would not be caught by shape).
- Pay schedules are calendar arithmetic (weekly/biweekly/semimonthly 15th+month-end/monthly); holidays and banking days are not modeled.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## When to hand off

- **To Erik (owner):** any approval-gated action, any connector/account tap, and any decision the README names as the owner's call.
- **To teammates (Finance Department (CFO org)):** `accounting-bookkeeping-agent` (Bookkeeper / Staff Accountant); `business-analytics-agent` (Business Intelligence Analyst); `cfo-finance-agent` (Chief Financial Officer); `firefly-agent` (Personal CFO); `insurance-agent` (Insurance & Risk Coordinator); `profit-loss-agent` (Financial Controller); `real-estate-agent` (Real Estate Analyst); `rekit-advisor` (Wealth Advisor); `tax-agent` (Tax Planning Coordinator).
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
| normal_demo | pass | exit=0 0.634s synthetic-labeled=True |
| test_suite | pass | exit=0 tests=13 1.366s |
| malformed_command | pass | exit=2 traceback=False |
| missing_data | pass | exit=2 traceback=False stderr=error: file not found: sandbox-missing-file.json |
| empty_input | pass | exit=0 traceback=False |
| secret_shaped | pass | exit=2 echoed=False refused-or-flagged=True |
| no_network_code | pass | no socket/urllib.request/requests/subprocess/eval imports |
| no_secret_echo | pass | secret-shaped string in output: False |
| dept_no_move_money | pass | cannot move money / approval-gated; evidence keywords: ['no payments', 'approval', 'supplied', 'you supply', 'no network'] |

## Limits + gate to real use

- **Supplied-data only:** no payroll connector; supplied register only, never pays. Real use = Erik supplies the exports/records named in the README.
- This is arithmetic on user-supplied rates, **not payroll compliance**: no tax tables, wage-base caps, garnishments, PTO accrual, filings, or direct deposit. Whoever supplies the rates owns their correctness; a real payroll still needs a provider/accountant review.
- Masking reduces exposure in reports; the input file itself still holds real names/rates if you put them there — store it like payroll data. Sensitive-field refusal is a guardrail, not a proof (a secret typed into a free-text name field would not be caught by shape).
- Pay schedules are calendar arithmetic (weekly/biweekly/semimonthly 15th+month-end/monthly); holidays and banking days are not modeled.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).
- Bundled demo/example data is synthetic and labeled; missing data is `unavailable`, never invented.

## Related files

- `README.md` — full usage, inputs, demo, honest limits
- `SYSTEM_PROMPT.md` — the agent's operating instructions and hard boundaries
- `LEARNING.md` — learning-loop wiring
- Fleet index: `../AGENTS_INDEX.md` · Org chart: `../ORG_CHART.md` · Live feed: `../../sandbox/fleet-live.json`

_Updated 2026-12-25 from this agent's code, README, SYSTEM_PROMPT.md, sandbox report, and live-connectors audit. Data-source status as of fleet feed 2026-12-25T12:03:10Z._
