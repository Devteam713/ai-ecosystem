"""Load + validate user-supplied JSON. Missing = unavailable, never invented."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path

class ErrandsError(ValueError): pass

def unavailable(reason): return {"value": None, "available": False, "reason": reason}

def mask(value, keep=4):
    if value is None: return None
    s = str(value)
    return "*" * len(s) if len(s) <= keep else "*" * (len(s)-keep) + s[-keep:]

def mask_email(value):
    if not value or "@" not in str(value): return mask(value)
    local, domain = str(value).split("@", 1)
    return (local[:1] + "***@" + domain) if local else "***@" + domain

def initials(name):
    parts = [p for p in str(name or "").replace("(", " ").replace(")", " ").split() if p]
    return ".".join(p[0].upper() for p in parts) + ("." if parts else "?")

def parse_date(value, field="date"):
    if value is None: return None
    try: return date.fromisoformat(str(value)[:10])
    except ValueError: raise ErrandsError(f"invalid {field}: {value!r} (want YYYY-MM-DD)")

def num(value, field):
    if value is None: return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ErrandsError(f"{field} must be a number, got {value!r}")
    if value < 0: raise ErrandsError(f"{field} must not be negative, got {value}")
    return float(value)

def pos_int(value, field):
    if value is None: return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ErrandsError(f"{field} must be a positive integer, got {value!r}")
    return value

def load_data(path):
    try: data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e: raise ErrandsError(f"cannot read {path}: {e.strerror or e}")
    except json.JSONDecodeError as e: raise ErrandsError(f"invalid JSON in {path}: {e}")
    if not isinstance(data, dict): raise ErrandsError("input file must be a JSON object")
    return validate(data)

def check_sections(data, sections):
    for s in sections:
        rows = data.get(s) or []
        if not isinstance(rows, list): raise ErrandsError(f"'{s}' must be a list")
        for r in rows:
            if not isinstance(r, dict): raise ErrandsError(f"each {s} entry must be an object")

def require(rows, field, section):
    for r in rows:
        if not r.get(field): raise ErrandsError(f"each {section} entry needs a '{field}'")

def as_of_date(data, override=None):
    return parse_date(override or data.get("as_of"), "as_of") or date.today()

def due_status(days_until, window):
    if days_until is None: return "unavailable"
    if days_until < 0: return "overdue"
    if days_until <= window: return "due_soon"
    return "ok"

SECTIONS = ("errands", "shopping", "appointments")
PRIORITIES = {"high", "medium", "low"}
ERRAND_STATUSES = {"open", "done", "deferred"}

def validate(data):
    check_sections(data, SECTIONS)
    require(data.get("errands") or [], "title", "errands")
    require(data.get("shopping") or [], "item", "shopping")
    require(data.get("appointments") or [], "title", "appointments")
    for e in data.get("errands") or []:
        if e.get("priority") is not None and e["priority"] not in PRIORITIES:
            raise ErrandsError(f"priority must be one of {sorted(PRIORITIES)}")
        if e.get("status") is not None and e["status"] not in ERRAND_STATUSES:
            raise ErrandsError(f"errand status must be one of {sorted(ERRAND_STATUSES)}")
        parse_date(e.get("due"), "due"); parse_date(e.get("last_done"), "last_done")
        pos_int(e.get("recurring_days"), "recurring_days")
    for s in data.get("shopping") or []:
        num(s.get("unit_price"), "unit_price")
        if s.get("qty") is not None:
            if isinstance(s["qty"], bool) or not isinstance(s["qty"], (int, float)) or s["qty"] <= 0:
                raise ErrandsError("qty must be a positive number")
    for a in data.get("appointments") or []:
        parse_date(a.get("proposed_date"), "proposed_date")
    return data

def coverage(data, as_of):
    return {"as_of": as_of.isoformat(), "data_label": data.get("_label"),
            "auto_booking": False,
            **{s: len(data.get(s) or []) for s in SECTIONS}}
