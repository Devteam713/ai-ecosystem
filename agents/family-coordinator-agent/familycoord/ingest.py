"""Load + validate user-supplied JSON. Missing = unavailable, never invented."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path

class FamilyError(ValueError): pass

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
    except ValueError: raise FamilyError(f"invalid {field}: {value!r} (want YYYY-MM-DD)")

def num(value, field):
    if value is None: return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FamilyError(f"{field} must be a number, got {value!r}")
    if value < 0: raise FamilyError(f"{field} must not be negative, got {value}")
    return float(value)

def pos_int(value, field):
    if value is None: return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise FamilyError(f"{field} must be a positive integer, got {value!r}")
    return value

def load_data(path):
    try: data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e: raise FamilyError(f"cannot read {path}: {e.strerror or e}")
    except json.JSONDecodeError as e: raise FamilyError(f"invalid JSON in {path}: {e}")
    if not isinstance(data, dict): raise FamilyError("input file must be a JSON object")
    return validate(data)

def check_sections(data, sections):
    for s in sections:
        rows = data.get(s) or []
        if not isinstance(rows, list): raise FamilyError(f"'{s}' must be a list")
        for r in rows:
            if not isinstance(r, dict): raise FamilyError(f"each {s} entry must be an object")

def require(rows, field, section):
    for r in rows:
        if not r.get(field): raise FamilyError(f"each {section} entry needs a '{field}'")

def as_of_date(data, override=None):
    return parse_date(override or data.get("as_of"), "as_of") or date.today()

def due_status(days_until, window):
    if days_until is None: return "unavailable"
    if days_until < 0: return "overdue"
    if days_until <= window: return "due_soon"
    return "ok"

SECTIONS = ("events", "gifts", "contacts", "notes")
GIFT_STATUSES = {"idea", "bought", "wrapped", "given"}

def validate(data):
    check_sections(data, SECTIONS)
    require(data.get("events") or [], "title", "events")
    require(data.get("gifts") or [], "person", "gifts")
    require(data.get("contacts") or [], "name", "contacts")
    require(data.get("notes") or [], "text", "notes")
    for e in data.get("events") or []:
        if not e.get("date"): raise FamilyError("each event needs a 'date'")
        parse_date(e["date"], "event date")
        if e.get("recurrence") not in (None, "annual"):
            raise FamilyError("event recurrence must be 'annual' or omitted")
    for g in data.get("gifts") or []:
        num(g.get("budget"), "budget"); num(g.get("spent"), "spent")
        parse_date(g.get("date"), "gift date")
        if g.get("status") is not None and g["status"] not in GIFT_STATUSES:
            raise FamilyError(f"gift status must be one of {sorted(GIFT_STATUSES)}")
    for c in data.get("contacts") or []:
        pos_int(c.get("cadence_days"), "cadence_days")
        parse_date(c.get("last_contact"), "last_contact")
    for n in data.get("notes") or []:
        parse_date(n.get("date"), "note date")
    return data

def coverage(data, as_of):
    return {"as_of": as_of.isoformat(), "data_label": data.get("_label"),
            "local_only": True,
            **{s: len(data.get(s) or []) for s in SECTIONS}}
