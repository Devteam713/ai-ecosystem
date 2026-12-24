"""Vehicle register (identifiers masked) + insurance/registration
renewal alerts."""
from __future__ import annotations

from .ingest import mask, num, parse_date, unavailable


def _renewal(sub, as_of, window_days, kind):
    if not sub:
        return unavailable(f"no {kind} record supplied for this vehicle")
    expires = parse_date(sub.get("expires"), f"{kind}.expires")
    out = {"provider": sub.get("provider"),
           "policy_number_masked": mask(sub.get("policy_number")),
           "expires": expires.isoformat() if expires else None,
           "premium_annual": num(sub.get("premium_annual"), "premium_annual"),
           "fee": num(sub.get("fee"), "fee")}
    out = {k: v for k, v in out.items() if v is not None}
    if expires is None:
        out["status"] = unavailable(f"{kind} expiry date not supplied")
        return out
    days = (expires - as_of).days
    out["days_remaining"] = days
    out["status"] = ("overdue" if days < 0 else
                     "due_soon" if days <= window_days else "ok")
    return out


def vehicle_register(data, as_of, window_days=30, vehicle_id=None):
    vehicles = []
    for v in data["vehicles"]:
        if vehicle_id and v["id"] != vehicle_id:
            continue
        vehicles.append({
            "id": v["id"],
            "name": v.get("name"),
            "year": v.get("year"), "make": v.get("make"),
            "model": v.get("model"),
            "vin_masked": mask(v.get("vin")),
            "plate_masked": mask(v.get("plate"), keep=2),
            "current_mileage": num(v.get("current_mileage"),
                                   "current_mileage"),
            "purchase_price": num(v.get("purchase_price"), "purchase_price"),
            "purchase_date": v.get("purchase_date"),
            "insurance": _renewal(v.get("insurance"), as_of, window_days,
                                  "insurance"),
            "registration": _renewal(v.get("registration"), as_of,
                                     window_days, "registration"),
        })
    if vehicle_id and not vehicles:
        from .ingest import FleetError
        raise FleetError(f"unknown vehicle id: {vehicle_id}")
    return {"window_days": window_days, "vehicles": vehicles}


def renewal_alerts(data, as_of, window_days=30, vehicle_id=None):
    """Only overdue / due-soon insurance + registration renewals."""
    reg = vehicle_register(data, as_of, window_days, vehicle_id)
    alerts = []
    for v in reg["vehicles"]:
        for kind in ("insurance", "registration"):
            r = v[kind]
            if isinstance(r, dict) and r.get("status") in ("overdue",
                                                           "due_soon"):
                alerts.append({"vehicle_id": v["id"], "kind": kind,
                               "expires": r["expires"],
                               "days_remaining": r["days_remaining"],
                               "status": r["status"]})
    alerts.sort(key=lambda a: a["days_remaining"])
    return {"window_days": window_days, "alerts": alerts,
            "alert_count": len(alerts)}
