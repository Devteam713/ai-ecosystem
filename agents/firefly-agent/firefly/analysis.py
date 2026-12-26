"""Firefly analysis engine. Pure functions over a Snapshot; every figure
carries its coverage. Read-only: no advice beyond general education,
no trade/move-money capability exists in this package."""
from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date

from .plaid_data import Snapshot

ASSET_TYPES = {"depository", "investment", "other"}
DEBT_TYPES = {"credit", "loan"}
TRANSFER_MARKERS = ("TRANSFER_IN", "TRANSFER_OUT", "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT")


def _bal(acct: dict) -> float | None:
    b = acct.get("balances") or {}
    v = b.get("current")
    return float(v) if isinstance(v, (int, float)) else None


def account_label(acct: dict) -> str:
    name = acct.get("name") or acct.get("official_name") or "account"
    sub = acct.get("subtype") or acct.get("type") or ""
    mask = acct.get("mask")
    label = f"{name} ({sub})" if sub else name
    return f"{label} …{mask}" if mask else label


def net_worth(snap: Snapshot) -> dict:
    assets = debt = cash = invested = 0.0
    unknown: list[str] = []
    rows = []
    for a in snap.accounts:
        bal = _bal(a)
        if bal is None:
            unknown.append(account_label(a))
            continue
        rows.append({"account": account_label(a), "type": a.get("type"),
                     "balance": bal})
        if a.get("type") in DEBT_TYPES:
            debt += bal
        else:
            assets += bal
            if a.get("type") == "depository":
                cash += bal
            elif a.get("type") == "investment":
                invested += bal
    return {"assets": assets, "debt": debt, "cash": cash,
            "invested": invested, "net_worth": assets - debt,
            "accounts": rows, "unknown_balance": unknown,
            "partial": snap.coverage.partial or bool(unknown)}


def _is_own_transfer(tx: dict) -> bool:
    pfc = (tx.get("personal_finance_category") or {}).get("detailed") or ""
    if any(pfc.startswith(m) for m in TRANSFER_MARKERS):
        return True
    cats = tx.get("category") or []
    return bool(cats) and cats[0] == "Transfer"


def spending(snap: Snapshot) -> dict:
    """Outflows in period, own-account transfers excluded. Plaid: + = out."""
    by_cat: dict[str, float] = defaultdict(float)
    by_merchant: dict[str, float] = defaultdict(float)
    total_out = total_in = 0.0
    n = 0
    for tx in snap.transactions:
        amt = tx.get("amount")
        if not isinstance(amt, (int, float)) or _is_own_transfer(tx):
            continue
        if amt > 0:
            total_out += amt
            n += 1
            pfc = (tx.get("personal_finance_category") or {}).get("primary")
            by_cat[pfc or (tx.get("category") or ["Uncategorized"])[0]] += amt
            by_merchant[tx.get("merchant_name") or tx.get("name") or "Unknown"] += amt
        elif amt < 0:
            total_in += -amt
    return {"total_out": total_out, "total_in": total_in,
            "net": total_in - total_out, "count": n,
            "by_category": sorted(by_cat.items(), key=lambda kv: -kv[1]),
            "by_merchant": sorted(by_merchant.items(), key=lambda kv: -kv[1]),
            "period": (snap.start_date, snap.end_date)}


def _stream_amount(stream: dict) -> float | None:
    for key in ("average_amount", "last_amount"):
        v = stream.get(key)
        if isinstance(v, dict) and isinstance(v.get("amount"), (int, float)):
            return abs(float(v["amount"]))
        if isinstance(v, (int, float)):
            return abs(float(v))
    return None


def _monthly(stream: dict) -> float | None:
    amt = _stream_amount(stream)
    if amt is None:
        return None
    freq = (stream.get("frequency") or "").upper()
    factor = {"WEEKLY": 52 / 12, "BIWEEKLY": 26 / 12, "SEMI_MONTHLY": 2.0,
              "MONTHLY": 1.0, "ANNUALLY": 1 / 12}.get(freq, 1.0)
    return amt * factor


def recurring(snap: Snapshot) -> dict:
    def rows(streams):
        out = []
        for s in streams:
            if s.get("is_active") is False:
                continue
            out.append({"name": s.get("merchant_name") or s.get("description") or "stream",
                        "monthly": _monthly(s), "frequency": s.get("frequency"),
                        "last_date": s.get("last_date")})
        return sorted(out, key=lambda r: -(r["monthly"] or 0))
    bills, income = rows(snap.outflow_streams), rows(snap.inflow_streams)
    return {"bills": bills, "income": income,
            "monthly_bills": sum(r["monthly"] or 0 for r in bills),
            "monthly_income": sum(r["monthly"] or 0 for r in income)}


def runway(snap: Snapshot, nw: dict, rec: dict, spend: dict) -> dict:
    """Months of cash at current burn. Burn = recurring bills + discretionary
    daily spend in period, whichever basis is larger; both shown."""
    days = max(1, (date.fromisoformat(snap.end_date)
                   - date.fromisoformat(snap.start_date)).days + 1)
    period_monthly_burn = spend["total_out"] / days * 30.44
    burn = max(rec["monthly_bills"], period_monthly_burn)
    months = (nw["cash"] / burn) if burn > 0 else None
    return {"cash": nw["cash"], "monthly_burn": burn,
            "recurring_monthly": rec["monthly_bills"],
            "period_monthly_spend": period_monthly_burn,
            "runway_months": months}


def due_soon(snap: Snapshot, today: date | None = None, within_days: int = 45) -> list[dict]:
    today = today or date.today()
    out = []
    for kind in ("credit", "student", "mortgage"):
        for item in snap.liabilities.get(kind) or []:
            due = item.get("next_payment_due_date")
            if not due:
                continue
            try:
                due_d = date.fromisoformat(str(due)[:10])
            except ValueError:
                continue
            if 0 <= (due_d - today).days <= within_days:
                out.append({"kind": kind, "due": due_d.isoformat(),
                            "minimum": item.get("minimum_payment_amount"),
                            "last_statement_balance": item.get("last_statement_balance")})
    return sorted(out, key=lambda r: r["due"])


def flags(snap: Snapshot, nw: dict, spend: dict) -> list[str]:
    out: list[str] = []
    if snap.coverage.partial:
        out.append("Partial coverage — totals cover linked accounts only, "
                   "not everything you own or owe.")
    if nw["assets"] > 0:
        for row in nw["accounts"]:
            if row["type"] not in DEBT_TYPES and row["balance"] / nw["assets"] > 0.8 \
                    and len(nw["accounts"]) > 1:
                out.append(f"Concentration: {row['account']} is "
                           f"{row['balance'] / nw['assets']:.0%} of linked assets.")
        if nw["cash"] / nw["assets"] > 0.9 and nw["invested"] == 0:
            out.append("Linked assets are almost entirely cash; no invested "
                       "balance is covered (brokerage may simply not be linked).")
    if nw["debt"] > 0 and nw["cash"] < nw["debt"]:
        out.append("Linked cash is below linked debt balances.")
    amounts = [tx["amount"] for tx in snap.transactions
               if isinstance(tx.get("amount"), (int, float)) and tx["amount"] > 0
               and not _is_own_transfer(tx)]
    if len(amounts) >= 8:
        med = statistics.median(amounts)
        for tx in snap.transactions:
            amt = tx.get("amount")
            if isinstance(amt, (int, float)) and amt > max(500.0, 8 * med) \
                    and not _is_own_transfer(tx):
                out.append(f"Large charge: ${amt:,.2f} at "
                           f"{tx.get('merchant_name') or tx.get('name') or 'unknown'} "
                           f"on {tx.get('date')} (median charge ${med:,.2f}).")
    return out


def analyze(snap: Snapshot, today: date | None = None) -> dict:
    nw, spend, rec = net_worth(snap), spending(snap), recurring(snap)
    return {"net_worth": nw, "spending": spend, "recurring": rec,
            "runway": runway(snap, nw, rec, spend),
            "due": due_soon(snap, today=today),
            "flags": flags(snap, nw, spend),
            "holdings_count": len(snap.holdings)}
