"""Fuel/mileage log: MPG (full-tank to full-tank) + cost per mile.

MPG method, stated in output: between two consecutive `full_tank: true`
fills, miles = odometer difference, gallons = every fill after the first
full up to and including the closing full. Fewer than two full fills, or
no odometer readings, means MPG is unavailable - never estimated.
Fuel cost per mile uses fills after the earliest entry over the odometer
span, so the first fill (bought before the span) is not charged to it.
"""
from __future__ import annotations

from .ingest import num, parse_date, rows_for, unavailable


def _entry_cost(e):
    total = num(e.get("total_cost"), "total_cost")
    if total is not None:
        return total
    gallons = num(e.get("gallons"), "gallons")
    price = num(e.get("price_per_gallon"), "price_per_gallon")
    if gallons is not None and price is not None:
        return round(gallons * price, 2)
    return None


def _vehicle_fuel(entries):
    entries = sorted(entries, key=lambda e: (
        e.get("odometer") is None, e.get("odometer") or 0,
        str(e.get("date") or "")))
    log, total_gallons, total_cost, cost_known = [], 0.0, 0.0, True
    for e in entries:
        gallons = num(e.get("gallons"), "gallons")
        cost = _entry_cost(e)
        if gallons is not None:
            total_gallons += gallons
        if cost is None:
            cost_known = False
        else:
            total_cost += cost
        log.append({"date": e.get("date"),
                    "odometer": num(e.get("odometer"), "odometer"),
                    "gallons": gallons, "cost": cost,
                    "full_tank": bool(e.get("full_tank"))})
    odos = [e["odometer"] for e in log if e["odometer"] is not None]
    miles = round(max(odos) - min(odos), 1) if len(odos) >= 2 else None

    segments, pending_gallons, anchor = [], 0.0, None
    for e in log:
        if anchor is None:
            if e["full_tank"] and e["odometer"] is not None:
                anchor = e
            continue
        if e["gallons"] is not None:
            pending_gallons += e["gallons"]
        if e["full_tank"] and e["odometer"] is not None:
            seg_miles = e["odometer"] - anchor["odometer"]
            if seg_miles > 0 and pending_gallons > 0:
                segments.append({
                    "from_odometer": anchor["odometer"],
                    "to_odometer": e["odometer"],
                    "miles": round(seg_miles, 1),
                    "gallons": round(pending_gallons, 3),
                    "mpg": round(seg_miles / pending_gallons, 2)})
            anchor, pending_gallons = e, 0.0
    if segments:
        mpg = {"value": round(sum(s["miles"] for s in segments) /
                              sum(s["gallons"] for s in segments), 2),
               "available": True,
               "method": "full-tank to full-tank, miles/gallons summed "
                         "over segments",
               "segments": segments}
    else:
        mpg = unavailable("MPG needs at least two full_tank fills with "
                          "odometer readings and gallons")
    later_costs = [e["cost"] for e in log[1:] if e["cost"] is not None]
    if miles and miles > 0 and later_costs and len(later_costs) == len(log) - 1:
        cpm = {"value": round(sum(later_costs) / miles, 4),
               "available": True,
               "method": "fuel cost of fills after the earliest entry / "
                         "odometer span"}
    else:
        cpm = unavailable("fuel cost per mile needs >=2 odometer readings "
                          "and a cost (total_cost or gallons x "
                          "price_per_gallon) on every fill after the first")
    return {
        "entries": len(log), "log": log,
        "total_gallons": round(total_gallons, 3) if log else None,
        "total_fuel_cost": round(total_cost, 2) if cost_known and log else
            unavailable("some fuel entries have no cost"),
        "miles_driven_in_log": miles,
        "mpg": mpg, "fuel_cost_per_mile": cpm,
    }


def fuel_summary(data, vehicle_id=None):
    out = {}
    for v in data["vehicles"]:
        if vehicle_id and v["id"] != vehicle_id:
            continue
        out[v["id"]] = _vehicle_fuel(rows_for(data, "fuel_log", v["id"]))
    if vehicle_id and not out:
        from .ingest import FleetError
        raise FleetError(f"unknown vehicle id: {vehicle_id}")
    return {"vehicles": out}
