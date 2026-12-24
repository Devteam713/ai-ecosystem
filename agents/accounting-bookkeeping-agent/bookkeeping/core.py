"""Bookkeeping: chart of accounts, balanced double-entry journal, ledger,
trial balance, bank reconciliation from CSV, period-close checklist.

This is the books, not the CFO/P&L agent: no forecasting, no KPI advice --
only recording and proving that debits equal credits. Amounts are
user-supplied; missing memos/dates/reconciliations are named unavailable,
never invented. Closing a period is approval-gated and only *proposes*
closing entries; nothing is posted anywhere. Stdlib only.
"""
from __future__ import annotations
import csv, io, json, re
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ACCOUNT_TYPES = ("asset", "liability", "equity", "revenue", "expense")
# Standard convention, stated not hidden: assets/expenses are debit-normal.
NORMAL = {"asset": "debit", "expense": "debit", "liability": "credit",
          "equity": "credit", "revenue": "credit"}
FORBIDDEN_FIELDS = {"password", "api_key", "token", "private_key", "seed",
                    "bank_account_number", "routing_number", "ssn"}

class RefusedError(ValueError):
    """Sensitive field offered; refused without echoing the value."""

def _money(x):
    v = float(Decimal(str(x)).quantize(Decimal("0.01"), ROUND_HALF_UP))
    return 0.0 if v == 0 else v  # never emit -0.0

def _unavailable(reason):
    return {"value": None, "available": False, "reason": reason}

def _check_forbidden(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).strip().lower() in FORBIDDEN_FIELDS and v not in (None, ""):
                raise RefusedError(f"sensitive field '{k}' refused: never "
                                   "supply secrets or bank numbers here")
            _check_forbidden(v)
    elif isinstance(obj, list):
        for v in obj:
            _check_forbidden(v)

def load_json(path):
    p = Path(path)
    if not p.exists():
        raise ValueError(f"file not found: {path}")
    data = json.loads(p.read_text(encoding="utf-8"))
    _check_forbidden(data)
    return data

def _num(v, field):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"'{field}' must be a number")
    if v < 0:
        raise ValueError(f"'{field}' must be >= 0, got {v}")
    return _money(v)

def validate_accounts(data) -> list:
    raw = data.get("accounts", []) if isinstance(data, dict) else []
    if not isinstance(raw, list):
        raise ValueError("accounts must be a list")
    out, seen = [], set()
    for i, a in enumerate(raw):
        if not isinstance(a, dict) or not a.get("code") or not a.get("name"):
            raise ValueError(f"account #{i}: 'code' and 'name' are required")
        code = str(a["code"]).strip()
        if code in seen:
            raise ValueError(f"duplicate account code: {code}")
        seen.add(code)
        atype = str(a.get("type") or "").strip().lower()
        if atype not in ACCOUNT_TYPES:
            raise ValueError(f"account {code}: type must be one of "
                             f"{ACCOUNT_TYPES}")
        normal = str(a.get("normal_balance") or NORMAL[atype]).strip().lower()
        if normal not in ("debit", "credit"):
            raise ValueError(f"account {code}: normal_balance debit|credit")
        out.append({"code": code, "name": str(a["name"]).strip(),
                    "type": atype, "normal_balance": normal,
                    "opening_debit": _num(a.get("opening_debit") or 0,
                                          "opening_debit"),
                    "opening_credit": _num(a.get("opening_credit") or 0,
                                           "opening_credit"),
                    "active": bool(a.get("active", True))})
    return out

def chart_of_accounts(data) -> dict:
    accts = validate_accounts(data)
    return {"account_count": len(accts),
            "by_type": dict(sorted(Counter(a["type"] for a in accts).items())),
            "accounts": accts,
            "convention": "asset/expense debit-normal, liability/equity/"
                          "revenue credit-normal unless overridden per account"}

def validate_journal(data, accounts=None) -> list:
    """Balanced enforcement: every entry's debits must equal its credits."""
    accts = accounts if accounts is not None else validate_accounts(data)
    known = {a["code"] for a in accts}
    raw = data.get("journal", []) if isinstance(data, dict) else []
    if not isinstance(raw, list):
        raise ValueError("journal must be a list")
    out, seen = [], set()
    for i, e in enumerate(raw):
        if not isinstance(e, dict):
            raise ValueError(f"journal entry #{i} must be an object")
        eid = str(e.get("id") or f"JE-{i+1}")
        if eid in seen:
            raise ValueError(f"duplicate journal entry id: {eid}")
        seen.add(eid)
        edate = e.get("date")
        if edate is not None:
            try:
                edate = date.fromisoformat(str(edate)[:10]).isoformat()
            except ValueError:
                raise ValueError(f"entry {eid}: date must be ISO YYYY-MM-DD")
        lines_raw = e.get("lines")
        if not isinstance(lines_raw, list) or len(lines_raw) < 2:
            raise ValueError(f"entry {eid}: needs at least 2 lines")
        lines = []
        for j, ln in enumerate(lines_raw):
            if not isinstance(ln, dict) or not ln.get("account"):
                raise ValueError(f"entry {eid} line #{j}: 'account' required")
            code = str(ln["account"]).strip()
            if known and code not in known:
                raise ValueError(f"entry {eid}: unknown account code {code} "
                                 "(not in chart of accounts)")
            debit = _num(ln.get("debit") or 0, "debit")
            credit = _num(ln.get("credit") or 0, "credit")
            if (debit > 0) == (credit > 0):
                raise ValueError(f"entry {eid} line #{j} ({code}): exactly "
                                 "one of debit/credit must be > 0")
            lines.append({"account": code, "debit": debit, "credit": credit})
        td = _money(sum(l["debit"] for l in lines))
        tc = _money(sum(l["credit"] for l in lines))
        if td != tc:
            raise ValueError(f"entry {eid} is UNBALANCED: debits {td} != "
                             f"credits {tc} (difference {_money(td-tc)}); "
                             "refusing to record it")
        out.append({"id": eid, "date": edate,
                    "memo": (str(e["memo"]).strip() if e.get("memo") else None),
                    "lines": lines, "total_debits": td, "total_credits": tc,
                    "balanced": True})
    return out

def journal_summary(data) -> dict:
    entries = validate_journal(data)
    return {"entry_count": len(entries),
            "total_debits": _money(sum(e["total_debits"] for e in entries)),
            "total_credits": _money(sum(e["total_credits"] for e in entries)),
            "all_balanced": all(e["balanced"] for e in entries),
            "missing_date": [e["id"] for e in entries if not e["date"]],
            "missing_memo": [e["id"] for e in entries if not e["memo"]],
            "entries": entries}

def ledger(data) -> dict:
    accts = validate_accounts(data)
    entries = validate_journal(data, accts)
    agg = {a["code"]: {"debits": a["opening_debit"],
                       "credits": a["opening_credit"], "line_count": 0}
           for a in accts}
    for e in entries:
        for ln in e["lines"]:
            agg[ln["account"]]["debits"] = _money(
                agg[ln["account"]]["debits"] + ln["debit"])
            agg[ln["account"]]["credits"] = _money(
                agg[ln["account"]]["credits"] + ln["credit"])
            agg[ln["account"]]["line_count"] += 1
    rows = []
    for a in accts:
        g = agg[a["code"]]
        debit_positive = _money(g["debits"] - g["credits"])
        normal_amt = (debit_positive if a["normal_balance"] == "debit"
                      else _money(-debit_positive))
        rows.append({**a, "total_debits": g["debits"],
                     "total_credits": g["credits"],
                     "line_count": g["line_count"],
                     "balance_debit_positive": debit_positive,
                     "balance_normal": normal_amt,
                     "negative_normal_balance": normal_amt < 0})
    return {"account_count": len(rows), "entry_count": len(entries),
            "accounts": rows,
            "negative_normal_balance_accounts":
                [r["code"] for r in rows if r["negative_normal_balance"]]}

def trial_balance(data) -> dict:
    led = ledger(data)
    rows, td, tc = [], 0.0, 0.0
    for r in led["accounts"]:
        bal = r["balance_debit_positive"]
        debit_col = bal if bal > 0 else 0.0
        credit_col = _money(-bal) if bal < 0 else 0.0
        td, tc = _money(td + debit_col), _money(tc + credit_col)
        rows.append({"code": r["code"], "name": r["name"], "type": r["type"],
                     "debit": debit_col, "credit": credit_col})
    return {"rows": rows, "total_debits": td, "total_credits": tc,
            "difference": _money(td - tc), "balanced": td == tc,
            "note": "balanced trial balance proves arithmetic, not that "
                    "entries were posted to the right accounts"}

def parse_bank_csv(text) -> list:
    """CSV with date,description,amount (signed: + in, - out)."""
    rows = [r for r in csv.DictReader(io.StringIO(text))
            if r and any((v or "").strip() for v in r.values())]
    if not rows:
        raise ValueError("CSV has no data rows")
    headers = {h.strip().lower(): h for h in rows[0] if h}
    for need in ("date", "description", "amount"):
        if need not in headers:
            raise ValueError(f"CSV needs date,description,amount columns; "
                             f"got {sorted(headers)}")
    out = []
    for i, r in enumerate(rows):
        raw_amt = str(r[headers["amount"]]).strip().replace("$", "") \
            .replace(",", "")
        neg = raw_amt.startswith("(") and raw_amt.endswith(")")
        try:
            amt = float(raw_amt.strip("()"))
        except ValueError:
            raise ValueError(f"row {i+2}: amount not a number")
        if neg:
            amt = -abs(amt)
        try:
            d = date.fromisoformat(
                str(r[headers["date"]]).strip()[:10]).isoformat()
        except ValueError:
            raise ValueError(f"row {i+2}: date must be ISO YYYY-MM-DD")
        out.append({"date": d,
                    "description": str(r[headers["description"]]).strip(),
                    "amount": _money(amt)})
    return out

def _norm_desc(s):
    return re.sub(r"[^a-z0-9 ]+", " ", str(s).lower()).split()

def reconcile(bank_rows, book_rows, date_window_days=3) -> dict:
    """Greedy match: equal amount, date within window; description overlap
    breaks ties. Unmatched items are reported, never force-matched."""
    if not isinstance(date_window_days, int) or date_window_days < 0:
        raise ValueError("date_window_days must be an integer >= 0")
    book = list(enumerate(book_rows))
    matched, unmatched_bank = [], []
    for bi, b in enumerate(bank_rows):
        cands = []
        for idx, k in book:
            if k["amount"] != b["amount"]:
                continue
            gap = abs((date.fromisoformat(b["date"])
                       - date.fromisoformat(k["date"])).days)
            if gap > date_window_days:
                continue
            overlap = len(set(_norm_desc(b["description"]))
                          & set(_norm_desc(k["description"])))
            cands.append((gap, -overlap, idx, k))
        if not cands:
            unmatched_bank.append({"index": bi, **b})
            continue
        cands.sort(key=lambda c: (c[0], c[1], c[2]))
        _, _, idx, k = cands[0]
        book = [(i, r) for i, r in book if i != idx]
        matched.append({"bank": b, "book": k})
    unmatched_book = [{"index": i, **r} for i, r in book]
    bank_total = _money(sum(r["amount"] for r in bank_rows))
    book_total = _money(sum(r["amount"] for r in book_rows))
    return {"bank_count": len(bank_rows), "book_count": len(book_rows),
            "matched_count": len(matched), "matched": matched,
            "unmatched_bank": unmatched_bank,
            "unmatched_book": unmatched_book,
            "bank_total": bank_total, "book_total": book_total,
            "difference_bank_minus_book": _money(bank_total - book_total),
            "fully_reconciled": not unmatched_bank and not unmatched_book,
            "matching_rule": f"equal amount + date within "
                             f"{date_window_days}d, description overlap "
                             "breaks ties; greedy, not optimal assignment"}

def close_checklist(data, period_end, bank_rows=None, book_rows=None) -> dict:
    try:
        pe = date.fromisoformat(str(period_end)[:10])
    except ValueError:
        raise ValueError("period_end must be an ISO date (YYYY-MM-DD)")
    items = []
    try:
        entries = validate_journal(data)
        items.append({"check": "journal_entries_balanced", "status": "pass",
                      "detail": f"{len(entries)} entries, debits=credits each"})
    except ValueError as e:
        entries = []
        items.append({"check": "journal_entries_balanced", "status": "fail",
                      "detail": str(e)})
    try:
        tb = trial_balance(data)
        items.append({"check": "trial_balance_balanced",
                      "status": "pass" if tb["balanced"] else "fail",
                      "detail": f"debits {tb['total_debits']} credits "
                                f"{tb['total_credits']}"})
    except ValueError as e:
        items.append({"check": "trial_balance_balanced", "status": "fail",
                      "detail": str(e)})
    after = [e["id"] for e in entries
             if e["date"] and date.fromisoformat(e["date"]) > pe]
    undated = [e["id"] for e in entries if not e["date"]]
    items.append({"check": "no_entries_after_period_end",
                  "status": "pass" if not after else "fail",
                  "detail": f"after {pe}: {after or 'none'}"})
    items.append({"check": "all_entries_dated",
                  "status": "pass" if not undated else "fail",
                  "detail": f"undated: {undated or 'none'}"})
    no_memo = [e["id"] for e in entries if not e["memo"]]
    items.append({"check": "all_entries_have_memo",
                  "status": "pass" if not no_memo else "warn",
                  "detail": f"missing memo: {no_memo or 'none'}"})
    if bank_rows is None or book_rows is None:
        items.append({"check": "bank_reconciled", "status": "unavailable",
                      "detail": "bank/book CSVs not supplied; reconciliation "
                                "cannot be claimed"})
    else:
        rec = reconcile(bank_rows, book_rows)
        items.append({"check": "bank_reconciled",
                      "status": "pass" if rec["fully_reconciled"] else "fail",
                      "detail": f"{rec['matched_count']} matched, "
                                f"{len(rec['unmatched_bank'])} unmatched bank, "
                                f"{len(rec['unmatched_book'])} unmatched book"})
    try:
        neg = ledger(data)["negative_normal_balance_accounts"]
        items.append({"check": "no_negative_normal_balances",
                      "status": "pass" if not neg else "warn",
                      "detail": f"negative normal balance: {neg or 'none'} "
                                "(can be legitimate; review, not auto-error)"})
    except ValueError as e:
        items.append({"check": "no_negative_normal_balances",
                      "status": "fail", "detail": str(e)})
    fails = [i["check"] for i in items if i["status"] == "fail"]
    return {"period_end": pe.isoformat(), "items": items,
            "ready_to_close": not fails,
            "blocking_failures": fails,
            "note": "checklist only; closing still needs explicit approval "
                    "and posts nothing by itself"}

def propose_close(data, period_end, retained_earnings_code=None,
                  approved=False, approved_by=None) -> dict:
    """Approval-gated: propose (never post) closing entry zeroing
    revenue/expense into a user-named retained-earnings equity account."""
    check = close_checklist(data, period_end)
    if not approved or not str(approved_by or "").strip():
        return {"status": "approval_required", "posted": False,
                "checklist": check,
                "gate": "refusing to propose closing entry without explicit "
                        "approval + approver name"}
    if not retained_earnings_code:
        return {"status": "unavailable", "posted": False,
                "checklist": check,
                "closing_entry": _unavailable(
                    "retained_earnings_code not supplied by user")}
    led = ledger(data)
    codes = {r["code"]: r for r in led["accounts"]}
    if retained_earnings_code not in codes:
        raise ValueError(f"retained earnings account {retained_earnings_code} "
                         "not in chart of accounts")
    if codes[retained_earnings_code]["type"] != "equity":
        raise ValueError("retained earnings account must be type equity")
    lines, net = [], 0.0  # net income = revenue - expense
    for r in led["accounts"]:
        if r["type"] not in ("revenue", "expense"):
            continue
        bal = r["balance_normal"]
        if bal == 0:
            continue
        if r["type"] == "revenue":
            lines.append({"account": r["code"],
                          "debit": bal if bal > 0 else 0.0,
                          "credit": _money(-bal) if bal < 0 else 0.0})
            net = _money(net + bal)
        else:
            lines.append({"account": r["code"],
                          "debit": _money(-bal) if bal < 0 else 0.0,
                          "credit": bal if bal > 0 else 0.0})
            net = _money(net - bal)
    if net != 0:
        lines.append({"account": retained_earnings_code,
                      "debit": _money(-net) if net < 0 else 0.0,
                      "credit": net if net > 0 else 0.0})
    td = _money(sum(l["debit"] for l in lines))
    tc = _money(sum(l["credit"] for l in lines))
    return {"status": "closing_entry_proposed_not_posted", "posted": False,
            "approved_by": str(approved_by).strip(), "checklist": check,
            "net_income_revenue_minus_expense": net,
            "closing_entry": {"date": str(period_end)[:10],
                              "memo": "PROPOSED closing entry (not posted)",
                              "lines": lines, "total_debits": td,
                              "total_credits": tc, "balanced": td == tc},
            "note": "review and post in your accounting system yourself; "
                    "this tool writes to no ledger"}
