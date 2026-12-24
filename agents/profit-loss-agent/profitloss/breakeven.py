"""Break-even analysis (educational math, not a profit promise).

    contribution per unit = price - variable cost per unit
    break-even units      = fixed costs / contribution per unit
    break-even revenue    = break-even units x price

Inputs come from explicit arguments when given; otherwise they are derived
from the transactions with the assumption stated in the output: average
price = revenue / quantity on revenue rows, variable cost = COGS /
quantity, fixed costs = opex (+ other_expense - other_income).  That
treats all COGS as variable and all opex as fixed, which is a modeling
choice, not a fact about the business -- pass explicit values to override.
Missing quantity and no explicit price/cost -> unavailable, never invented.
"""
from __future__ import annotations

import math

from .ingest import Dataset
from .statement import (_r, _signed_amount, build_statement, classify,
                        select_rows, unavailable)


def break_even(price: float | None = None,
               variable_cost: float | None = None,
               fixed_costs: float | None = None,
               ds: Dataset | None = None, period: str | None = None,
               basis: str = "all",
               category_overrides: dict[str, str] | None = None,
               expenses_negative: bool = False) -> dict:
    sources: dict[str, str] = {}
    derived: dict = {}
    if ds is not None and (price is None or variable_cost is None
                           or fixed_costs is None):
        stmt = build_statement(ds, period=period, basis=basis,
                               category_overrides=category_overrides,
                               expenses_negative=expenses_negative)
        if not stmt["available"]:
            return {"available": False, "reason": stmt["reason"],
                    "coverage": ds.coverage()}
        rows, _ = select_rows(ds, period=period, basis=basis)
        qty = sum(r["quantity"] for r in rows
                  if classify(r.get("category"), category_overrides)
                  == "revenue" and r.get("quantity") is not None)
        s = stmt["statement"]
        derived = {"revenue": s["revenue"]["total"],
                   "cogs": s["cogs"]["total"],
                   "quantity_on_revenue_rows": _r(qty) if qty else None,
                   "period": period or "all", "basis_view": basis}
        if price is None and qty:
            price = s["revenue"]["total"] / qty
            sources["price"] = "derived: revenue / quantity on revenue rows"
        if variable_cost is None and qty:
            variable_cost = s["cogs"]["total"] / qty
            sources["variable_cost"] = ("derived: COGS / quantity "
                                        "(assumes COGS is variable)")
        if fixed_costs is None:
            fixed_costs = (s["opex"]["total"] + s["other_expense"]["total"]
                           - s["other_income"]["total"])
            sources["fixed_costs"] = ("derived: opex + other_expense - "
                                      "other_income (assumes opex is fixed)")
    for name, val in (("price", price), ("variable_cost", variable_cost),
                      ("fixed_costs", fixed_costs)):
        if val is not None and name not in sources:
            sources[name] = "explicit argument"

    missing = [n for n, v in (("price", price),
                              ("variable_cost", variable_cost),
                              ("fixed_costs", fixed_costs)) if v is None]
    if missing:
        return {"available": False,
                "reason": "break-even inputs unavailable: "
                          + ", ".join(missing) +
                          " (supply them explicitly, or provide "
                          "transactions with revenue, COGS and quantity)",
                "derived_from_data": derived, "input_sources": sources}
    if price <= 0:
        return {"available": False,
                "reason": f"price must be positive, got {_r(price)}",
                "input_sources": sources}
    contribution = price - variable_cost
    if contribution <= 0:
        return {"available": False,
                "reason": "no break-even exists at these inputs: price "
                          f"{_r(price)} does not exceed variable cost "
                          f"{_r(variable_cost)} per unit, so each unit "
                          "loses or makes nothing toward fixed costs",
                "price": _r(price), "variable_cost": _r(variable_cost),
                "contribution_per_unit": _r(contribution),
                "input_sources": sources}
    if fixed_costs < 0:
        return {"available": False,
                "reason": f"fixed costs are negative ({_r(fixed_costs)}); "
                          "check other_income/other_expense classification",
                "input_sources": sources}
    units = fixed_costs / contribution
    return {
        "available": True,
        "price_per_unit": _r(price),
        "variable_cost_per_unit": _r(variable_cost),
        "contribution_per_unit": _r(contribution),
        "contribution_margin_pct": _r(contribution / price * 100),
        "fixed_costs": _r(fixed_costs),
        "break_even_units": _r(units),
        "break_even_units_whole": math.ceil(units),
        "break_even_revenue": _r(units * price),
        "input_sources": sources,
        "derived_from_data": derived,
        "formula": "units = fixed_costs / (price - variable_cost); "
                   "revenue = units x price",
        "note": "Break-even is arithmetic at the stated inputs, not a "
                "forecast or profit promise; it moves if price, unit "
                "cost or fixed costs move.",
    }
