"""Load + validate the user-supplied home JSON file.

Schema (every section optional; missing = unavailable, never invented):
{
  "_label": "SYNTHETIC ..." (optional; echoed in every output),
  "as_of": "2026-12-24" (optional; default today, --as-of overrides),
  "inventory": [{"id","name","room","value","purchase_date",
                 "warranty_expires","serial_number"}],
  "maintenance": [{"task","area","last_done","interval_days","next_due"}],
  "bills": [{"name","amount","frequency" (weekly|monthly|quarterly|
             semiannual|annual),"due_day" (1-31) and/or "next_due",
             "autopay","account_number"}],
  "warranties": [{"item","provider","expires","coverage"}],
  "people": ["Alex", "Sam"],
  "chores": [{"name","interval_days","start_offset_days"}],
  "chore_log": [{"chore","person","date","done"}]
}
Warranties also derive from inventory items carrying warranty_expires.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path


class HomeError(ValueError):
    pass


def unavailable(reason):
    return {"value": None, "available": False, "reason": reason}


def mask(value, keep=4):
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
        raise HomeError(f"invalid {field}: {value!r} (want YYYY-MM-DD)")


def num(value, field):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HomeError(f"{field} must be a number, got {value!r}")
    if value < 0:
        raise HomeError(f"{field} must not be negative, got {value}")
    return float(value)


def load_home(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise HomeError(f"cannot read {path}: {e.strerror or e}")
    except json.JSONDecodeError as e:
        raise HomeError(f"invalid JSON in {path}: {e}")
    if not isinstance(data, dict):
        raise HomeError("home file must be a JSON object")
    return validate(data)


def validate(data):
    for section in ("inventory", "maintenance", "bills", "warranties",
                    "chores", "chore_log", "people"):
        rows = data.get(section) or []
        if not isinstance(rows, list):
            raise HomeError(f"'{section}' must be a list")
    ids = set()
    for item in data.get("inventory") or []:
        if not isinstance(item, dict) or not item.get("name"):
            raise HomeError("each inventory item needs a 'name'")
        if item.get("id") is not None:
            if item["id"] in ids:
                raise HomeError(f"duplicate inventory id: {item['id']}")
            ids.add(item["id"])
        num(item.get("value"), "value")
        parse_date(item.get("purchase_date"), "purchase_date")
        parse_date(item.get("warranty_expires"), "warranty_expires")
    for b in data.get("bills") or []:
        if not isinstance(b, dict) or not b.get("name"):
            raise HomeError("each bill needs a 'name'")
        num(b.get("amount"), "amount")
        parse_date(b.get("next_due"), "next_due")
        due_day = b.get("due_day")
        if due_day is not None and not (isinstance(due_day, int)
                                        and 1 <= due_day <= 31):
            raise HomeError(f"bill {b['name']}: due_day must be 1-31")
    for section in ("maintenance", "warranties", "chores", "chore_log"):
        for r in data.get(section) or []:
            if not isinstance(r, dict):
                raise HomeError(f"each {section} entry must be an object")
    return data


def as_of_date(data, override=None):
    return parse_date(override or data.get("as_of"), "as_of") or date.today()


def coverage(data, as_of):
    return {
        "as_of": as_of.isoformat(),
        "data_label": data.get("_label"),
        "inventory_items": len(data.get("inventory") or []),
        "maintenance_tasks": len(data.get("maintenance") or []),
        "bills": len(data.get("bills") or []),
        "warranties": len(data.get("warranties") or []),
        "people": len(data.get("people") or []),
        "chores": len(data.get("chores") or []),
        "chore_log_entries": len(data.get("chore_log") or []),
    }
