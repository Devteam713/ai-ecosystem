"""Load + validate the user-supplied fleet JSON file.

Schema (all sections optional except vehicles; missing = unavailable):
{
  "_label": "SYNTHETIC ..." (optional; echoed in every output),
  "as_of": "2026-12-24" (optional; default today, --as-of overrides),
  "vehicles": [{"id","name","year","make","model","vin","plate",
                "current_mileage","purchase_price","purchase_date",
                "purchase_mileage",
                "insurance": {"provider","policy_number","expires",
                              "premium_annual"},
                "registration": {"expires","fee"}}],
  "maintenance": [{"vehicle_id","task","last_done_date",
                   "last_done_mileage","interval_days","interval_miles",
                   "next_due_date","next_due_mileage"}],
  "fuel_log": [{"vehicle_id","date","odometer","gallons","total_cost",
                "price_per_gallon","full_tank"}],
  "repairs": [{"vehicle_id","date","description","cost","odometer","shop"}],
  "expenses": [{"vehicle_id","date","category","amount"}]
}
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path


class FleetError(ValueError):
    pass


def unavailable(reason):
    return {"value": None, "available": False, "reason": reason}


def mask(value, keep=4):
    """Mask an identifier, keeping only the last `keep` characters."""
    if value is None:
        return None
    s = str(value)
    if len(s) <= keep:
        return "*" * len(s)
    return "*" * (len(s) - keep) + s[-keep:]


def parse_date(value, field="date"):
    if value is None:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise FleetError(f"invalid {field}: {value!r} (want YYYY-MM-DD)")


def num(value, field):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FleetError(f"{field} must be a number, got {value!r}")
    if value < 0:
        raise FleetError(f"{field} must not be negative, got {value}")
    return float(value)


def load_fleet(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise FleetError(f"cannot read {path}: {e.strerror or e}")
    except json.JSONDecodeError as e:
        raise FleetError(f"invalid JSON in {path}: {e}")
    if not isinstance(data, dict):
        raise FleetError("fleet file must be a JSON object")
    return validate(data)


def validate(data):
    vehicles = data.get("vehicles") or []
    if not isinstance(vehicles, list) or not vehicles:
        raise FleetError("fleet file needs a non-empty 'vehicles' list")
    ids = set()
    for v in vehicles:
        if not isinstance(v, dict) or not v.get("id"):
            raise FleetError("each vehicle needs an 'id'")
        if v["id"] in ids:
            raise FleetError(f"duplicate vehicle id: {v['id']}")
        ids.add(v["id"])
        num(v.get("current_mileage"), "current_mileage")
        num(v.get("purchase_price"), "purchase_price")
        num(v.get("purchase_mileage"), "purchase_mileage")
        parse_date(v.get("purchase_date"), "purchase_date")
        for section in ("insurance", "registration"):
            sub = v.get(section) or {}
            if not isinstance(sub, dict):
                raise FleetError(f"vehicle {v['id']}: {section} must be an object")
            parse_date(sub.get("expires"), f"{section}.expires")
    warnings = []
    for section in ("maintenance", "fuel_log", "repairs", "expenses"):
        rows = data.get(section) or []
        if not isinstance(rows, list):
            raise FleetError(f"'{section}' must be a list")
        for r in rows:
            if not isinstance(r, dict):
                raise FleetError(f"each {section} entry must be an object")
            if r.get("vehicle_id") not in ids:
                warnings.append(
                    f"{section} entry references unknown vehicle_id "
                    f"{r.get('vehicle_id')!r}; excluded from per-vehicle totals")
            parse_date(r.get("date") or r.get("last_done_date"), "date")
    data["_warnings"] = warnings
    data["_vehicle_ids"] = ids
    return data


def as_of_date(data, override=None):
    d = parse_date(override or data.get("as_of"), "as_of")
    return d or date.today()


def coverage(data, as_of):
    return {
        "as_of": as_of.isoformat(),
        "data_label": data.get("_label"),
        "vehicles": len(data.get("vehicles") or []),
        "maintenance_tasks": len(data.get("maintenance") or []),
        "fuel_entries": len(data.get("fuel_log") or []),
        "repairs": len(data.get("repairs") or []),
        "expenses": len(data.get("expenses") or []),
        "warnings": data.get("_warnings", []),
    }


def rows_for(data, section, vehicle_id=None):
    rows = [r for r in (data.get(section) or [])
            if r.get("vehicle_id") in data["_vehicle_ids"]]
    if vehicle_id is not None:
        if vehicle_id not in data["_vehicle_ids"]:
            raise FleetError(f"unknown vehicle id: {vehicle_id} "
                             f"(known: {sorted(data['_vehicle_ids'])})")
        rows = [r for r in rows if r.get("vehicle_id") == vehicle_id]
    return rows
