# Payroll Agent

Masked employee pay register and gross-to-net calculation over payroll
data **you supply** as JSON: hourly/salary pay, overtime, deductions,
employer contributions, pay schedules, payroll summary. Python 3.12,
standard library only; no network, no connectors, **no payments sent**.

**No built-in tax law.** There are no statutory rates, brackets, or
"typical" percentages anywhere in this code. Every tax/benefit rate,
overtime multiplier, and fixed deduction must be supplied by the user in
the input; a missing one makes the affected figure `unavailable` with a
reason — never invented. Names are masked to initials and employee ids
to their last 3 characters in every output; SSN, bank account/routing,
and secret fields are **refused** (without echoing the value). Bundled
examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/payroll-agent
python3 -m payroll demo
python3 -m payroll register payroll.json
python3 -m payroll run payroll.json
python3 -m payroll summary payroll.json
python3 -m payroll schedule --frequency biweekly --first-pay-date 2026-01-16 --count 6
python3 -m payroll finalize payroll.json --approve --approved-by Erik
python3 -m unittest discover -s tests -v   # 13 tests
```

JSON on stdout; exit **0** ok (unavailable figures in-band), **2**
usage/input error (including refused sensitive fields).

Input JSON: `{"pay_period": {...}, "employees": [...]}`. Employee:
`id`, `name`, `department`, `pay_type` (`hourly`|`salary`),
`hourly_rate`, `hours_regular`, `hours_overtime`,
`overtime_multiplier` (user-supplied; overtime hours without it →
gross unavailable), `salary_amount` (per period), `bonus`, `other_pay`,
`deductions`, `employer_contributions`. A deduction:
`{"name", "kind": "rate"|"fixed", "rate": 0.10, "basis": "gross"|"taxable",
"amount": 25, "category": "tax"|"benefit"|"other", "pre_tax": bool}`.
Rates are fractions in [0,1] (a percent like `10` is rejected).
**Absent `deductions` ≠ empty list**: absent means net is unavailable;
`[]` means the user stated there are none, so net = gross.

## How gross-to-net works

Pre-tax deductions apply first (rate deductions on gross); taxable gross
= gross − pre-tax total; remaining deductions apply on their user-stated
basis (`gross` or `taxable`). Employer contributions are computed the
same way and reported as employer cost = gross + contributions, or
unavailable if not supplied. Summary totals cover available rows only
and are labeled `complete: false` when anyone is unavailable.

## Approval gate

A run is `draft_pending_approval`. `finalize` without `--approve` and a
named `--approved-by` returns `approval_required` and finalizes nothing.
Even approved, status is `finalized_for_external_processing` with
`payments_sent: false` — paying people happens in an external
payroll/bank system Erik controls, never from this tool.

## Demo (real run; synthetic data)

`python3 -m payroll demo` — **invented employees and invented
user-supplied rates**, biweekly period ending 2026-01-14. 4 employees
(3 hourly, 1 salary). Employee `***001`: 80h × $20 + 5h overtime × 1.5
(user-supplied multiplier) = **gross $1,750**; 5% pre-tax benefit
($87.50) → taxable $1,662.50; 10% example tax ($166.25) + $25 fixed →
**net $1,471.25**; employer cost $1,820 with the 4% user-supplied
contribution. Salary employee: gross $3,200, net $2,816. Third: gross =
net $720 (explicitly no deductions). Fourth: **gross/net unavailable**
(no hourly rate supplied — named, not filled in). Summary over the 3
available: gross **$5,670**, net **$5,007.25**, deductions $662.75,
labeled incomplete. Biweekly schedule from 2026-01-16: 01-16, 01-30,
02-13, 02-27. Finalize without approval: `approval_required`,
`payments_sent: false`.

## LangChain tools

`payroll/langchain_tools.py`: `payroll_register`, `payroll_calculate`,
`payroll_schedule`, `payroll_finalize` — JSON strings, `@tool` when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT` forbids built-in tax rates, requires masking, and gates
finalizing on Erik's explicit named approval.

## Honest limits / gates

- This is arithmetic on user-supplied rates, **not payroll compliance**:
  no tax tables, wage-base caps, garnishments, PTO accrual, filings, or
  direct deposit. Whoever supplies the rates owns their correctness;
  a real payroll still needs a provider/accountant review.
- Masking reduces exposure in reports; the input file itself still holds
  real names/rates if you put them there — store it like payroll data.
  Sensitive-field refusal is a guardrail, not a proof (a secret typed
  into a free-text name field would not be caught by shape).
- Pay schedules are calendar arithmetic (weekly/biweekly/semimonthly
  15th+month-end/monthly); holidays and banking days are not modeled.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
