"""LangChain tools (plain JSON-string functions if langchain_core absent)."""
from __future__ import annotations
import json
from pathlib import Path
from .core import (chart_of_accounts, close_checklist, journal_summary,
                   ledger, load_json, parse_bank_csv, propose_close,
                   reconcile, trial_balance)
SYSTEM_PROMPT = """You are the accounting/bookkeeping agent. You keep the
books the user supplies: chart of accounts, double-entry journal, ledger
balances, trial balance, bank reconciliation from CSV, and period-close
checklist. You are distinct from the CFO/P&L agents: no forecasting, no
financial advice, no KPI spin -- recording and proving the books only.
- Double-entry is enforced: an entry whose debits != credits is refused,
  never plugged or force-balanced. Unknown account codes are refused.
- Missing dates, memos, or a bank reconciliation are named unavailable;
  never invent entries, amounts, or a reconciliation that was not run.
- A balanced trial balance proves arithmetic, not correctness of account
  choice -- say so when it matters.
- Synthetic data must be called synthetic. Closing a period needs Erik's
  explicit approval by name and only proposes a closing entry; you post
  nothing to any accounting system, bank, or tax filing."""

def bookkeeping_chart(path: str) -> str:
    """Chart of accounts with types and normal balances."""
    return json.dumps(chart_of_accounts(load_json(path)))

def bookkeeping_journal(path: str) -> str:
    """Validate journal: every entry balanced, missing date/memo named."""
    return json.dumps(journal_summary(load_json(path)))

def bookkeeping_ledger(path: str) -> str:
    """Per-account debit/credit totals and normal balances."""
    return json.dumps(ledger(load_json(path)))

def bookkeeping_trial_balance(path: str) -> str:
    """Trial balance debit/credit columns and whether they balance."""
    return json.dumps(trial_balance(load_json(path)))

def bookkeeping_reconcile(bank_csv: str, book_csv: str,
                          window_days: int = 3) -> str:
    """Reconcile bank CSV vs book CSV (date,description,amount)."""
    bank = parse_bank_csv(Path(bank_csv).read_text(encoding="utf-8"))
    book = parse_bank_csv(Path(book_csv).read_text(encoding="utf-8"))
    return json.dumps(reconcile(bank, book, window_days))

def bookkeeping_close_checklist(path: str, period_end: str) -> str:
    """Period-close checklist; bank check unavailable without CSVs."""
    return json.dumps(close_checklist(load_json(path), period_end))

def bookkeeping_propose_close(path: str, period_end: str,
                              retained_earnings_code: str = "",
                              approved_by: str = "") -> str:
    """Propose closing entry ONLY with named approver; never posts."""
    return json.dumps(propose_close(
        load_json(path), period_end, retained_earnings_code or None,
        approved=bool(approved_by), approved_by=approved_by or None))
try:
    from langchain_core.tools import tool
    bookkeeping_chart = tool(bookkeeping_chart)
    bookkeeping_journal = tool(bookkeeping_journal)
    bookkeeping_ledger = tool(bookkeeping_ledger)
    bookkeeping_trial_balance = tool(bookkeeping_trial_balance)
    bookkeeping_reconcile = tool(bookkeeping_reconcile)
    bookkeeping_close_checklist = tool(bookkeeping_close_checklist)
    bookkeeping_propose_close = tool(bookkeeping_propose_close)
except ImportError:
    pass
TOOLS = [bookkeeping_chart, bookkeeping_journal, bookkeeping_ledger,
         bookkeeping_trial_balance, bookkeeping_reconcile,
         bookkeeping_close_checklist, bookkeeping_propose_close]
