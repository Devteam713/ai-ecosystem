"""Load + validate user-supplied JSON. Missing = unavailable, never invented."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path

class CareerError(ValueError): pass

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
    except ValueError: raise CareerError(f"invalid {field}: {value!r} (want YYYY-MM-DD)")

def num(value, field):
    if value is None: return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CareerError(f"{field} must be a number, got {value!r}")
    if value < 0: raise CareerError(f"{field} must not be negative, got {value}")
    return float(value)

def pos_int(value, field):
    if value is None: return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise CareerError(f"{field} must be a positive integer, got {value!r}")
    return value

def load_data(path):
    try: data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e: raise CareerError(f"cannot read {path}: {e.strerror or e}")
    except json.JSONDecodeError as e: raise CareerError(f"invalid JSON in {path}: {e}")
    if not isinstance(data, dict): raise CareerError("input file must be a JSON object")
    return validate(data)

def check_sections(data, sections):
    for s in sections:
        rows = data.get(s) or []
        if not isinstance(rows, list): raise CareerError(f"'{s}' must be a list")
        for r in rows:
            if not isinstance(r, dict): raise CareerError(f"each {s} entry must be an object")

def require(rows, field, section):
    for r in rows:
        if not r.get(field): raise CareerError(f"each {section} entry needs a '{field}'")

def as_of_date(data, override=None):
    return parse_date(override or data.get("as_of"), "as_of") or date.today()

def due_status(days_until, window):
    if days_until is None: return "unavailable"
    if days_until < 0: return "overdue"
    if days_until <= window: return "due_soon"
    return "ok"

SECTIONS = ("applications", "resume_versions", "interview_prep", "skills")
APP_STATUSES = {"saved", "applied", "screen", "interview", "offer", "rejected", "withdrawn"}

def validate(data):
    check_sections(data, SECTIONS)
    require(data.get("applications") or [], "company", "applications")
    require(data.get("applications") or [], "role", "applications")
    require(data.get("resume_versions") or [], "version", "resume_versions")
    require(data.get("skills") or [], "name", "skills")
    for a in data.get("applications") or []:
        if a.get("status") is not None and a["status"] not in APP_STATUSES:
            raise CareerError(f"application status must be one of {sorted(APP_STATUSES)}")
        parse_date(a.get("applied_date"), "applied_date")
        parse_date(a.get("next_step_date"), "next_step_date")
    for r in data.get("resume_versions") or []:
        parse_date(r.get("date"), "resume date")
    for p in data.get("interview_prep") or []:
        parse_date(p.get("date"), "prep date")
        if p.get("topics") is not None and not isinstance(p["topics"], list):
            raise CareerError("interview_prep topics must be a list")
    for s in data.get("skills") or []:
        parse_date(s.get("issued"), "issued"); parse_date(s.get("expires"), "expires")
    return data

def coverage(data, as_of):
    return {"as_of": as_of.isoformat(), "data_label": data.get("_label"),
            "user_entered_only": True,
            **{s: len(data.get(s) or []) for s in SECTIONS}}
