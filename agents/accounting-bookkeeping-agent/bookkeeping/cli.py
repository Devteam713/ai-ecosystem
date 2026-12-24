"""CLI: python3 -m bookkeeping <command> ...  JSON on stdout.
Exit 0 ok (unavailable in-band), 2 usage/input error (incl. unbalanced)."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (chart_of_accounts, close_checklist, journal_summary,
                   ledger, load_json, parse_bank_csv, propose_close,
                   reconcile, trial_balance)
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

def _rows(path):
    return parse_bank_csv(Path(path).read_text(encoding="utf-8")) if path else None

def _demo() -> dict:
    data = load_json(EXAMPLES / "synthetic_books.json")
    bank = _rows(EXAMPLES / "synthetic_bank.csv")
    book = _rows(EXAMPLES / "synthetic_book_cash.csv")
    return {"demo": True, "data_label": data["_label"],
            "chart": chart_of_accounts(data),
            "journal": journal_summary(data),
            "ledger": ledger(data), "trial_balance": trial_balance(data),
            "reconciliation_synthetic_csvs": reconcile(bank, book),
            "close_checklist_2026-01-31": close_checklist(
                data, "2026-01-31", bank, book),
            "propose_close_without_approval": {
                k: propose_close(data, "2026-01-31")[k]
                for k in ("status", "posted", "gate")}}

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="bookkeeping",
        description="Chart of accounts, balanced journal, ledger, trial "
                    "balance, bank reconciliation, close checklist.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    for name in ("chart", "journal", "ledger", "trial-balance"):
        s = sub.add_parser(name); s.add_argument("file")
    s = sub.add_parser("reconcile"); s.add_argument("bank_csv")
    s.add_argument("book_csv"); s.add_argument("--window-days", type=int, default=3)
    s = sub.add_parser("close-checklist"); s.add_argument("file")
    s.add_argument("--period-end", required=True)
    s.add_argument("--bank-csv"); s.add_argument("--book-csv")
    s = sub.add_parser("propose-close"); s.add_argument("file")
    s.add_argument("--period-end", required=True)
    s.add_argument("--retained-earnings-code")
    s.add_argument("--approve", action="store_true")
    s.add_argument("--approved-by")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            out = _demo()
        elif a.cmd == "reconcile":
            out = reconcile(_rows(a.bank_csv), _rows(a.book_csv),
                            a.window_days)
        else:
            data = load_json(a.file)
            label = data.get("_label") if isinstance(data, dict) else None
            if a.cmd == "chart":
                out = chart_of_accounts(data)
            elif a.cmd == "journal":
                out = journal_summary(data)
            elif a.cmd == "ledger":
                out = ledger(data)
            elif a.cmd == "trial-balance":
                out = trial_balance(data)
            elif a.cmd == "close-checklist":
                out = close_checklist(data, a.period_end, _rows(a.bank_csv),
                                      _rows(a.book_csv))
            else:
                out = propose_close(data, a.period_end,
                                    a.retained_earnings_code,
                                    approved=a.approve,
                                    approved_by=a.approved_by)
            if label:
                out["data_label"] = label
        print(json.dumps(out, indent=2, default=str)); return 0
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
if __name__ == "__main__":
    raise SystemExit(main())
