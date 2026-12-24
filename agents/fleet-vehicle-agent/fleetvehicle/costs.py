"""Repair history + total cost of ownership (TCO).

TCO = purchase_price + fuel + repairs + other expenses, each component
reported separately. If any component is missing, the TCO total is
unavailable (the known subtotal is still shown, labeled as such) -
a partial sum is never presented as the total. Insurance premiums are
NOT added: premium_annual is a rate, not money paid; record actual
insurance/registration payments under "expenses" to include them.
"""
from __future__ import annotations

from .fuel import fuel_summary
from .ingest import num, rows_for, unavailable


def repair_history(data, vehicle_id=None):
    out = {}
    for v in data["vehicles"]:
        if vehicle_id and v["id"] != vehicle_id:
            continue
        repairs = sorted(rows_for(data, "repairs", v["id"]),
                         key=lambda r: str(r.get("date") or ""))
        items, total, known = [], 0.0, True
        for r in repairs:
            cost = num(r.get("cost"), "cost")
            if cost is None:
                known = False
            else:
                total += cost
            items.append({"date": r.get("date"),
                          "description": r.get("description"),
                          "cost": cost,
                          "odometer": num(r.get("odometer"), "odometer"),
                          "shop": r.get("shop")})
        out[v["id"]] = {
            "repairs": items, "repair_count": len(items),
            "total_repair_cost": round(total, 2) if known else
                unavailable("some repairs have no cost recorded")}
    if vehicle_id and not out:
        from .ingest import FleetError
        raise FleetError(f"unknown vehicle id: {vehicle_id}")
    return {"vehicles": out}


def _expense_total(data, vid):
    rows = rows_for(data, "expenses", vid)
    by_category, total = {}, 0.0
    for r in rows:
        amount = num(r.get("amount"), "amount")
        if amount is None:
            return unavailable("some expenses have no amount recorded"), {}
        total += amount
        cat = r.get("category") or "uncategorized"
        by_category[cat] = round(by_category.get(cat, 0.0) + amount, 2)
    return round(total, 2), by_category


def cost_of_ownership(data, vehicle_id=None):
    fuel = fuel_summary(data, vehicle_id)["vehicles"]
    repairs = repair_history(data, vehicle_id)["vehicles"]
    out = {}
    for v in data["vehicles"]:
        vid = v["id"]
        if vehicle_id and vid != vehicle_id:
            continue
        purchase = num(v.get("purchase_price"), "purchase_price")
        fuel_cost = fuel[vid]["total_fuel_cost"]
        repair_cost = repairs[vid]["total_repair_cost"]
        expense_total, by_category = _expense_total(data, vid)
        components = {
            "purchase_price": purchase if purchase is not None else
                unavailable("purchase_price not supplied"),
            "fuel": fuel_cost,
            "repairs": repair_cost,
            "other_expenses": expense_total,
            "other_expenses_by_category": by_category,
        }
        known = [c for c in (purchase, fuel_cost, repair_cost, expense_total)
                 if isinstance(c, (int, float))]
        missing = [name for name, c in
                   (("purchase_price", purchase), ("fuel", fuel_cost),
                    ("repairs", repair_cost), ("other_expenses", expense_total))
                   if not isinstance(c, (int, float))]
        known_subtotal = round(sum(known), 2)
        tco = (known_subtotal if not missing else unavailable(
            f"missing component(s): {', '.join(missing)}; "
            f"known subtotal is {known_subtotal}"))
        current = num(v.get("current_mileage"), "current_mileage")
        bought_at = num(v.get("purchase_mileage"), "purchase_mileage")
        miles_owned = (round(current - bought_at, 1)
                       if current is not None and bought_at is not None
                       and current > bought_at else None)
        if isinstance(tco, (int, float)) and miles_owned:
            per_mile = {"value": round(tco / miles_owned, 4),
                        "available": True,
                        "method": "TCO / (current_mileage - purchase_mileage)"}
        else:
            per_mile = unavailable(
                "needs a complete TCO and both current_mileage and "
                "purchase_mileage")
        out[vid] = {"components": components,
                    "known_subtotal": known_subtotal,
                    "total_cost_of_ownership": tco,
                    "miles_owned": miles_owned,
                    "tco_cost_per_mile": per_mile}
    return {"vehicles": out,
            "note": "insurance premium_annual is a rate, not money paid, "
                    "and is excluded; record actual payments under "
                    "'expenses' to include them"}
