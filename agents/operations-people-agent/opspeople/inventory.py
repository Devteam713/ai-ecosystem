"""Inventory: reorder point, safety stock, EOQ, days of cover.

Formulas (planning math, stated in output):
  safety_stock = z * sigma_daily_demand * sqrt(lead_time_days)
                 (only when safety_stock itself is not supplied)
  reorder_point = daily_demand * lead_time_days + safety_stock
  EOQ = sqrt(2 * annual_demand * ordering_cost / holding_cost_per_unit_year)
  holding_cost_per_unit_year = holding_rate * unit_cost (if not supplied)
  days_of_cover = on_hand / daily_demand
Missing inputs -> that metric is unavailable with a reason, never assumed.
"""
from __future__ import annotations

import math

from .ingest import map_rows, parse_number, r2, unavailable

ALIASES = {
    "sku": ["sku", "item", "item_id", "product", "product_id", "part_number"],
    "name": ["name", "description", "item_name", "product_name"],
    "on_hand": ["on_hand", "quantity_on_hand", "stock", "inventory",
                "qty_on_hand", "units_on_hand"],
    "daily_demand": ["daily_demand", "demand_per_day", "avg_daily_demand",
                     "average_daily_demand", "usage_per_day"],
    "annual_demand": ["annual_demand", "demand_per_year", "yearly_demand",
                      "annual_usage"],
    "lead_time_days": ["lead_time_days", "lead_time", "lead_days"],
    "safety_stock": ["safety_stock", "safety_units"],
    "demand_stddev_daily": ["demand_stddev_daily", "daily_demand_stddev",
                            "sigma_daily", "demand_sigma"],
    "service_z": ["service_z", "z_score", "service_level_z"],
    "unit_cost": ["unit_cost", "cost_per_unit", "price_per_unit"],
    "ordering_cost": ["ordering_cost", "order_cost", "cost_per_order"],
    "holding_cost_per_unit_year": ["holding_cost_per_unit_year",
                                   "holding_cost", "carrying_cost_per_unit"],
    "holding_rate": ["holding_rate", "holding_cost_rate", "carrying_rate"],
    "vendor": ["vendor", "supplier"],
}

FORMULAS = {
    "reorder_point": "daily_demand * lead_time_days + safety_stock",
    "safety_stock_derived": "service_z * demand_stddev_daily * "
                            "sqrt(lead_time_days)",
    "eoq": "sqrt(2 * annual_demand * ordering_cost / "
           "holding_cost_per_unit_year)",
    "days_of_cover": "on_hand / daily_demand",
}


def _item(row: dict) -> dict:
    n = {k: parse_number(row.get(k)) for k in ALIASES
         if k not in ("sku", "name", "vendor")}
    derived = []
    daily, annual = n["daily_demand"], n["annual_demand"]
    if daily is None and annual is not None:
        daily = annual / 365.0
        derived.append("daily_demand = annual_demand / 365")
    if annual is None and daily is not None:
        annual = daily * 365.0
        derived.append("annual_demand = daily_demand * 365")

    reasons = {}
    safety = n["safety_stock"]
    if safety is None:
        if None not in (n["service_z"], n["demand_stddev_daily"],
                        n["lead_time_days"]):
            safety = (n["service_z"] * n["demand_stddev_daily"]
                      * math.sqrt(n["lead_time_days"]))
            derived.append("safety_stock from service_z * sigma * sqrt(lead)")
        else:
            reasons["safety_stock"] = ("needs safety_stock, or service_z + "
                                       "demand_stddev_daily + lead_time_days")
    reorder = None
    if None not in (daily, n["lead_time_days"], safety):
        reorder = daily * n["lead_time_days"] + safety
    else:
        missing = [f for f, v in (("daily/annual demand", daily),
                                  ("lead_time_days", n["lead_time_days"]),
                                  ("safety_stock", safety)) if v is None]
        reasons["reorder_point"] = "missing: " + ", ".join(missing)

    holding = n["holding_cost_per_unit_year"]
    if holding is None and None not in (n["holding_rate"], n["unit_cost"]):
        rate = n["holding_rate"]
        if rate > 1:  # supplied as a percent, e.g. 20 means 20%
            rate = rate / 100.0
            derived.append("holding_rate > 1 read as percent")
        holding = rate * n["unit_cost"]
        derived.append("holding_cost = holding_rate * unit_cost")
    eoq = None
    if None not in (annual, n["ordering_cost"], holding) and holding > 0:
        eoq = math.sqrt(2 * annual * n["ordering_cost"] / holding)
    else:
        missing = [f for f, v in (("annual/daily demand", annual),
                                  ("ordering_cost", n["ordering_cost"]),
                                  ("holding cost (or holding_rate + "
                                   "unit_cost)", holding)) if v is None]
        reasons["eoq"] = ("missing: " + ", ".join(missing) if missing
                          else "holding cost must be > 0")

    cover = (n["on_hand"] / daily
             if None not in (n["on_hand"], daily) and daily > 0 else None)
    if cover is None:
        reasons["days_of_cover"] = "needs on_hand and daily/annual demand > 0"

    status = "unknown"
    if None not in (n["on_hand"], reorder):
        status = "below_reorder_point" if n["on_hand"] <= reorder else "ok"
    elif n["on_hand"] is not None and n["on_hand"] <= 0:
        status = "out_of_stock"
    suggested = None
    if status in ("below_reorder_point", "out_of_stock"):
        # Cover the shortfall to the reorder point, at least one EOQ if known.
        shortfall = max(0.0, (reorder or 0) - (n["on_hand"] or 0))
        suggested = r2(max(shortfall, eoq or 0)) or None
        if suggested is None:
            reasons["suggested_order_qty"] = (
                "below reorder point but EOQ/shortfall unavailable")
    elif status == "ok":
        suggested = 0.0

    return {
        "sku": row.get("sku"), "name": row.get("name"),
        "vendor": row.get("vendor"),
        "on_hand": r2(n["on_hand"]), "daily_demand": r2(daily),
        "annual_demand": r2(annual), "lead_time_days": r2(n["lead_time_days"]),
        "safety_stock": r2(safety), "reorder_point": r2(reorder),
        "eoq": r2(eoq), "days_of_cover": r2(cover),
        "unit_cost": r2(n["unit_cost"]),
        "inventory_value": (r2(n["on_hand"] * n["unit_cost"])
                            if None not in (n["on_hand"], n["unit_cost"])
                            else None),
        "status": status, "suggested_order_qty": suggested,
        "derived": derived, "unavailable": reasons,
    }


def inventory_analysis(ds) -> dict:
    rows, coverage = map_rows(ds, ALIASES)
    items = [_item(r) for r in rows]
    below = [i for i in items if i["status"] in
             ("below_reorder_point", "out_of_stock")]
    values = [i["inventory_value"] for i in items
              if i["inventory_value"] is not None]
    return {
        "coverage": coverage,
        "formulas": FORMULAS,
        "items": items,
        "summary": {
            "skus": len(items),
            "below_reorder_point": len(below),
            "below_reorder_skus": [i["sku"] for i in below],
            "total_inventory_value": (
                {"value": r2(sum(values)), "available": True,
                 "basis": f"{len(values)}/{len(items)} SKUs with on_hand "
                          "and unit_cost"}
                if values else unavailable("no SKU has both on_hand and "
                                           "unit_cost")),
            "suggested_order_units_total": r2(sum(
                i["suggested_order_qty"] or 0 for i in items)),
        },
        "notes": ["EOQ assumes steady demand and fixed ordering/holding "
                  "costs; it is a planning quantity, not a purchase order.",
                  "Suggested qty = max(reorder shortfall, EOQ) when at or "
                  "below the reorder point, else 0."],
    }
