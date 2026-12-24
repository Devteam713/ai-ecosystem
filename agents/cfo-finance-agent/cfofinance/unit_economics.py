"""Unit economics and break-even.

Per-unit figures need units_sold. CAC needs new_customers (spend per
existing customer is reported under its own name, never relabeled CAC).
LTV needs an explicit churn_rate_pct; without one it is unavailable -
no retention curve is invented. Break-even needs fixed_costs and a
contribution margin per unit, from price/variable-cost columns when
present, else from (revenue - cogs) / units with that assumption stated.
"""
from __future__ import annotations

from .ingest import Dataset, available, r2, unavailable


def _sum(ds: Dataset, f: str) -> tuple[float | None, int]:
    vals = [r[f] for r in ds.periods if r.get(f) is not None]
    return (sum(vals), len(vals)) if vals else (None, 0)


def unit_economics(ds: Dataset) -> dict:
    rev, _ = _sum(ds, "revenue")
    cogs, _ = _sum(ds, "cogs")
    units, unit_periods = _sum(ds, "units_sold")
    spend, _ = _sum(ds, "marketing_spend")
    new_cust, _ = _sum(ds, "new_customers")
    latest = ds.latest() or {}
    customers = latest.get("customers")
    gross = rev - cogs if rev is not None and cogs is not None else None

    def per_unit(total, label):
        if total is None or not units:
            return unavailable(f"needs {label} and units_sold")
        return available(r2(total / units), total=r2(total),
                         units=units, periods_with_units=unit_periods)

    cac = (available(r2(spend / new_cust),
                     method="total marketing_spend / total new_customers "
                            "over the dataset window")
           if spend is not None and new_cust
           else unavailable("needs marketing_spend and new_customers; "
                            "spend per existing customer is not CAC"))
    spend_per_customer = (
        available(r2(spend / customers),
                  method="latest-period marketing_spend is NOT used; this "
                         "is total window spend / latest customers - a "
                         "rough intensity ratio, not CAC",
                  note="interpret with care")
        if spend is not None and customers
        else unavailable("needs marketing_spend and customers"))
    # LTV: monthly gross profit per customer / monthly churn rate.
    churn = latest.get("churn_rate_pct")
    gp_per_customer_period = None
    gp_periods = [r for r in ds.periods
                  if r.get("revenue") is not None and r.get("cogs") is not None
                  and r.get("customers")]
    if gp_periods:
        gp_per_customer_period = sum(
            (r["revenue"] - r["cogs"]) / r["customers"]
            for r in gp_periods) / len(gp_periods)
    if gp_per_customer_period is None:
        ltv = unavailable("needs revenue, cogs and customers by period")
    elif not churn:
        ltv = unavailable(
            "needs an explicit churn_rate_pct column; LTV is not "
            "estimated without a stated churn/retention assumption",
            gross_profit_per_customer_per_period=r2(gp_per_customer_period))
    else:
        ltv = available(
            r2(gp_per_customer_period / (churn / 100)),
            method="avg monthly gross profit per customer / monthly "
                   "churn rate (geometric lifetime = 1/churn months)",
            churn_rate_pct=churn,
            implied_lifetime_months=round(100 / churn, 2))
    ltv_cac = (available(round(ltv["value"] / cac["value"], 2))
               if ltv["available"] and cac["available"] and cac["value"]
               else unavailable("needs both LTV and CAC"))
    return {
        "revenue_per_unit": per_unit(rev, "revenue"),
        "cogs_per_unit": per_unit(cogs, "cogs"),
        "gross_profit_per_unit": per_unit(gross, "revenue and cogs"),
        "gross_profit_per_customer_per_period": (
            available(r2(gp_per_customer_period),
                      periods_used=len(gp_periods))
            if gp_per_customer_period is not None
            else unavailable("needs revenue, cogs and customers")),
        "cac": cac,
        "marketing_spend_per_customer": spend_per_customer,
        "ltv_gross_profit": ltv,
        "ltv_cac_ratio": ltv_cac,
    }


def break_even(ds: Dataset) -> dict:
    """Latest period with fixed_costs; contribution as documented above."""
    rec = None
    for r in reversed(ds.periods):
        if r.get("fixed_costs") is not None:
            rec = r
            break
    if rec is None:
        return {"available": False,
                "reason": "needs a fixed_costs column (the fixed/variable "
                          "split is not inferred from opex/cogs)"}
    fixed = rec["fixed_costs"]
    price, var = rec.get("price_per_unit"), rec.get("variable_cost_per_unit")
    contribution, method = None, None
    if price is not None and var is not None:
        contribution, method = price - var, \
            "price_per_unit - variable_cost_per_unit (reported columns)"
    elif rec.get("revenue") is not None and rec.get("cogs") is not None \
            and rec.get("units_sold"):
        contribution = (rec["revenue"] - rec["cogs"]) / rec["units_sold"]
        price = rec["revenue"] / rec["units_sold"]
        method = ("(revenue - cogs) / units_sold; ASSUMES cogs is fully "
                  "variable and price is revenue/units - state a "
                  "price_per_unit/variable_cost_per_unit split if that "
                  "assumption is wrong")
    if contribution is None:
        return {"available": False, "period": rec["period"],
                "reason": "needs price_per_unit + variable_cost_per_unit, "
                          "or revenue + cogs + units_sold"}
    if contribution <= 0:
        return {"available": True, "period": rec["period"],
                "fixed_costs": r2(fixed),
                "contribution_per_unit": r2(contribution),
                "break_even_units": None,
                "reason": "contribution per unit <= 0: every unit sold "
                          "loses money before fixed costs, so no finite "
                          "break-even exists at current price/cost"}
    be_units = fixed / contribution
    out = {
        "available": True, "period": rec["period"],
        "fixed_costs": r2(fixed),
        "price_per_unit": r2(price),
        "contribution_per_unit": r2(contribution),
        "contribution_method": method,
        "break_even_units": round(be_units, 2),
        "break_even_revenue": r2(be_units * price) if price else None,
        "actual_units": rec.get("units_sold"),
        "actual_revenue": r2(rec.get("revenue")),
    }
    if rec.get("revenue") and out["break_even_revenue"] is not None:
        out["margin_of_safety_pct"] = round(
            (rec["revenue"] - out["break_even_revenue"])
            / rec["revenue"] * 100, 2)
    return out
