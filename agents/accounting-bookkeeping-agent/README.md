# Accounting/Bookkeeping Agent

The books over data **you supply**: chart of accounts, double-entry
journal with **balanced enforcement**, ledger balances, trial balance,
bank reconciliation from CSV, and a period-close checklist with an
approval-gated proposed closing entry. Python 3.12, standard library
only; no network, no connectors, nothing posted anywhere.

Distinct from the CFO/P&L agents: no forecasting, no KPI advice, no
financial spin — recording and proving that debits equal credits.
Missing dates/memos and un-run reconciliations are named unavailable,
never invented. Bundled examples are labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/accounting-bookkeeping-agent
python3 -m bookkeeping demo
python3 -m bookkeeping chart books.json
python3 -m bookkeeping journal books.json
python3 -m bookkeeping ledger books.json
python3 -m bookkeeping trial-balance books.json
python3 -m bookkeeping reconcile bank.csv book_cash.csv [--window-days 3]
python3 -m bookkeeping close-checklist books.json --period-end 2026-01-31 [--bank-csv bank.csv --book-csv book.csv]
python3 -m bookkeeping propose-close books.json --period-end 2026-01-31 \
    --retained-earnings-code 3100 --approve --approved-by Erik
python3 -m unittest discover -s tests -v   # 12 tests
```

JSON on stdout; exit **0** ok (unavailable in-band), **2** usage/input
error — including an unbalanced journal entry, which is refused with
its debit/credit difference, never plugged.

Input JSON: `{"accounts": [...], "journal": [...]}`. Account: `code`,
`name`, `type` (`asset`|`liability`|`equity`|`revenue`|`expense`),
optional `normal_balance` override (default convention, stated in
output: asset/expense debit-normal, the rest credit-normal),
`opening_debit`/`opening_credit`. Journal entry: `id`, `date`, `memo`,
`lines: [{account, debit|credit}]` — at least 2 lines, each line exactly
one side > 0, account must exist in the chart, debits must equal credits.

Bank/book CSVs: `date,description,amount` (signed, + in / − out;
`(15.00)` parses as −15). Reconciliation matches greedily on equal
amount + date within the window (default 3 days), description overlap
breaking ties; unmatched items on both sides are reported, never
force-matched.

## Approval gate

`propose-close` without `--approve` and a named `--approved-by` returns
`approval_required`. With approval it still only **proposes** the
closing entry (revenue/expense zeroed into a user-named retained
earnings equity account; missing account → unavailable) with
`posted: false`. Posting happens in Erik's accounting system, by him.

## Demo (real run; synthetic data)

`python3 -m bookkeeping demo` — **invented books**, January 2026.
Chart: **8 accounts** (2 asset, 2 equity, 2 expense, 1 liability,
1 revenue). Journal: **5 entries, all balanced, $3,950** total debits;
JE-5 deliberately has no memo and is named in `missing_memo`. Ledger:
Cash $6,400, Receivables $0, Payables $150, Revenue $2,000, expenses
$750. Trial balance: **$7,150 = $7,150, balanced**. Reconciliation of
the synthetic CSVs: **3 matched**; unmatched bank item −$15 (bank fee),
unmatched book item −$50 (outstanding check); bank $1,385 vs book
$1,350, difference $35 — **not** fully reconciled, so the close
checklist for 2026-01-31 blocks on `bank_reconciled` (memo check warns).
Without CSVs that check reports `unavailable`, never pass. Approved
proposed close: net income (revenue − expense) **$1,250** credited to
Retained Earnings in a balanced $2,000 entry — proposed, not posted.

## LangChain tools

`bookkeeping/langchain_tools.py`: `bookkeeping_chart`,
`bookkeeping_journal`, `bookkeeping_ledger`,
`bookkeeping_trial_balance`, `bookkeeping_reconcile`,
`bookkeeping_close_checklist`, `bookkeeping_propose_close` — JSON
strings, `@tool` when `langchain_core` is importable, plain functions
otherwise. `SYSTEM_PROMPT` enforces balanced-or-refused and gates
closing on Erik's explicit named approval.

## Honest limits / gates

- A balanced trial balance proves arithmetic, **not** that entries hit
  the right accounts, period, or amounts — garbage in, balanced garbage
  out. No tax, GAAP/IFRS judgment, accrual/depreciation schedules, or
  filings; an accountant still owns those calls.
- Reconciliation matching is greedy (equal amount + date window), not
  optimal assignment; identical-amount items can pair wrongly — the
  unmatched lists and matched pairs are shown for human review.
- Single JSON input, no database/locking/multi-user; this is a
  calculator over supplied books, not a system of record.
- Learning hook: see LEARNING.md (feedback-driven adaptation, not ML).

## License

MIT — see LICENSE.
