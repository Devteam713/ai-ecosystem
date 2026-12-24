"""P&L, balance sheet and cash-flow statements from per-period records.

Derived lines (gross profit, operating income, net income, FCF, ratios)
are computed only when every input they need is present; otherwise the
line is reported unavailable with the missing field named. Absent
depreciation/interest/tax/other_income are NOT assumed zero for net
income unless the caller passes assume_zero_optional=True, in which case
the assumption is stated in the output.
"""
from __future__ import annotations

from .ingest import Dataset, available, r2, unavailable

_OPTIONAL_PNL = ("depreciation_amortization", "interest_expense",
                 "tax_expense", "other_income")


def _pct(num: float | None, den: float | None) -> float | None:
    if num is None or not den:
        return None
    return round(num / den * 100, 2)


def pnl_period(rec: dict, assume_zero_optional: bool = False) -> dict:
    rev, cogs, opex = rec.get("revenue"), rec.get("cogs"), rec.get("opex")
    out: dict = {"period": rec["period"]}
    for f in ("revenue", "cogs", "opex") + _OPTIONAL_PNL:
        out[f] = r2(rec.get(f))
    gross = rev - cogs if rev is not None and cogs is not None else None
    out["gross_profit"] = r2(gross)
    out["gross_margin_pct"] = _pct(gross, rev)
    op_inc = gross - opex if gross is not None and opex is not None else None
    out["operating_income"] = r2(op_inc)
    out["operating_margin_pct"] = _pct(op_inc, rev)
    missing_opt = [f for f in _OPTIONAL_PNL if rec.get(f) is None]
    if op_inc is None:
        out["net_income"] = unavailable(
            "needs revenue, cogs and opex for this period")
    elif missing_opt and not assume_zero_optional:
        out["net_income"] = unavailable(
            "operating income is known, but net income also needs "
            + ", ".join(missing_opt)
            + " (pass --assume-zero-optional to treat absent lines as 0)")
    else:
        net = op_inc \
            - (rec.get("depreciation_amortization") or 0) \
            - (rec.get("interest_expense") or 0) \
            - (rec.get("tax_expense") or 0) \
            + (rec.get("other_income") or 0)
        extra = {"assumed_zero": missing_opt} if missing_opt else {}
        out["net_income"] = available(r2(net), **extra)
    out["net_margin_pct"] = _pct(
        out["net_income"]["value"] if out["net_income"]["available"] else None,
        rev)
    # EBITDA approximation only when D&A is actually reported.
    da = rec.get("depreciation_amortization")
    out["ebitda_approx"] = (
        available(r2(op_inc + da),
                  method="operating income + depreciation_amortization; "
                         "operating income here is after opex, before D&A "
                         "only if D&A was not already inside opex in the "
                         "source export - verify against your chart of "
                         "accounts")
        if op_inc is not None and da is not None
        else unavailable("needs operating income and "
                         "depreciation_amortization"))
    return out


def profit_and_loss(ds: Dataset, assume_zero_optional: bool = False) -> dict:
    rows = [pnl_period(r, assume_zero_optional) for r in ds.periods]
    totals = {}
    for f in ("revenue", "cogs", "opex", "gross_profit", "operating_income"):
        vals = [r[f] for r in rows if r[f] is not None]
        totals[f] = r2(sum(vals)) if vals else None
        totals[f"{f}_periods"] = len(vals)
    nets = [r["net_income"]["value"] for r in rows
            if r["net_income"]["available"]]
    totals["net_income"] = r2(sum(nets)) if nets else None
    totals["net_income_periods"] = len(nets)
    totals["gross_margin_pct"] = _pct(totals["gross_profit"],
                                      totals["revenue"])
    return {"periods": rows, "totals": totals,
            "assume_zero_optional": assume_zero_optional}


def balance_sheet(ds: Dataset) -> dict:
    """Latest period balance sheet + ratios + accounting-identity check."""
    # Latest period that carries any balance-sheet field.
    rec = None
    for r in reversed(ds.periods):
        if any(r.get(f) is not None for f in
               ("cash", "total_assets", "total_liabilities", "equity")):
            rec = r
            break
    if rec is None:
        return {"available": False,
                "reason": "no balance-sheet fields (cash / total_assets / "
                          "total_liabilities / equity) in any period"}
    ca = rec.get("current_assets")
    if ca is None:
        parts = [rec.get(f) for f in ("cash", "accounts_receivable",
                                      "inventory", "other_current_assets")]
        ca = sum(p for p in parts if p is not None) \
            if any(p is not None for p in parts) else None
        ca_method = ("sum of reported current-asset components "
                     "(cash, receivables, inventory, other); understated "
                     "if a component is missing from the export")
    else:
        ca_method = "reported current_assets"
    cl = rec.get("current_liabilities")
    ta, tl, eq = (rec.get("total_assets"), rec.get("total_liabilities"),
                  rec.get("equity"))
    identity = unavailable("needs total_assets, total_liabilities and equity")
    if None not in (ta, tl, eq):
        diff = round(ta - (tl + eq), 2)
        identity = available(
            diff, balanced=abs(diff) <= max(1.0, abs(ta) * 0.001),
            note="assets - (liabilities + equity); 0 means the sheet "
                 "balances (tolerance: max(1, 0.1% of assets))")
    return {
        "available": True,
        "period": rec["period"],
        "cash": r2(rec.get("cash")),
        "accounts_receivable": r2(rec.get("accounts_receivable")),
        "inventory": r2(rec.get("inventory")),
        "current_assets": r2(ca), "current_assets_method": ca_method,
        "total_assets": r2(ta),
        "accounts_payable": r2(rec.get("accounts_payable")),
        "current_liabilities": r2(cl),
        "total_liabilities": r2(tl),
        "equity": r2(eq),
        "working_capital": r2(ca - cl) if ca is not None and cl is not None
                           else None,
        "current_ratio": (round(ca / cl, 3)
                          if ca is not None and cl else None),
        "debt_to_equity": (round(tl / eq, 3)
                           if tl is not None and eq else None),
        "accounting_identity_difference": identity,
        "history_cash": [{"period": r["period"], "cash": r2(r.get("cash"))}
                         for r in ds.periods if r.get("cash") is not None],
    }


def cash_flow(ds: Dataset) -> dict:
    rows = []
    for rec in ds.periods:
        ocf = rec.get("operating_cash_flow")
        icf = rec.get("investing_cash_flow")
        fin = rec.get("financing_cash_flow")
        capex = rec.get("capex")
        parts = [v for v in (ocf, icf, fin) if v is not None]
        net_change = r2(sum(parts)) if len(parts) == 3 else None
        rows.append({
            "period": rec["period"],
            "operating_cash_flow": r2(ocf),
            "investing_cash_flow": r2(icf),
            "financing_cash_flow": r2(fin),
            "capex": r2(capex),
            "free_cash_flow": (
                available(r2(ocf - abs(capex)),
                          method="operating_cash_flow - |capex|")
                if ocf is not None and capex is not None
                else unavailable("needs operating_cash_flow and capex; "
                                 "investing_cash_flow is not assumed to "
                                 "be capex")),
            "net_change_in_cash": (
                available(net_change,
                          method="operating + investing + financing")
                if net_change is not None
                else unavailable("needs all three cash-flow sections")),
        })
    totals = {}
    for f in ("operating_cash_flow", "investing_cash_flow",
              "financing_cash_flow", "capex"):
        vals = [r[f] for r in rows if r[f] is not None]
        totals[f] = r2(sum(vals)) if vals else None
        totals[f"{f}_periods"] = len(vals)
    fcf = [r["free_cash_flow"]["value"] for r in rows
           if r["free_cash_flow"]["available"]]
    totals["free_cash_flow"] = r2(sum(fcf)) if fcf else None
    return {"periods": rows, "totals": totals}
