"""Load + validate user-supplied JSON. Missing = unavailable, never invented."""
from __future__ import annotations
import json
from datetime import date
from pathlib import Path

class SecurityError(ValueError): pass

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
    except ValueError: raise SecurityError(f"invalid {field}: {value!r} (want YYYY-MM-DD)")

def num(value, field):
    if value is None: return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SecurityError(f"{field} must be a number, got {value!r}")
    if value < 0: raise SecurityError(f"{field} must not be negative, got {value}")
    return float(value)

def pos_int(value, field):
    if value is None: return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise SecurityError(f"{field} must be a positive integer, got {value!r}")
    return value

def load_data(path):
    try: data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e: raise SecurityError(f"cannot read {path}: {e.strerror or e}")
    except json.JSONDecodeError as e: raise SecurityError(f"invalid JSON in {path}: {e}")
    if not isinstance(data, dict): raise SecurityError("input file must be a JSON object")
    return validate(data)

def check_sections(data, sections):
    for s in sections:
        rows = data.get(s) or []
        if not isinstance(rows, list): raise SecurityError(f"'{s}' must be a list")
        for r in rows:
            if not isinstance(r, dict): raise SecurityError(f"each {s} entry must be an object")

def require(rows, field, section):
    for r in rows:
        if not r.get(field): raise SecurityError(f"each {section} entry needs a '{field}'")

def as_of_date(data, override=None):
    return parse_date(override or data.get("as_of"), "as_of") or date.today()

def due_status(days_until, window):
    if days_until is None: return "unavailable"
    if days_until < 0: return "overdue"
    if days_until <= window: return "due_soon"
    return "ok"

SECTIONS = ("assets", "checklist_runs", "incidents", "maintenance")
ASSET_TYPES = {"lock", "camera", "light", "alarm", "sensor", "other"}
ASSET_STATUSES = {"ok", "offline", "needs_attention", "unknown"}
# This agent is an inventory/register only: it must never carry camera
# feeds, stream URLs, or credentials. Reject them at the door.
FORBIDDEN_KEYS = {"feed_url", "stream_url", "rtsp_url", "video_url", "password",
                  "pin", "code", "access_code", "alarm_code", "wifi_password"}

def validate(data):
    check_sections(data, SECTIONS)
    require(data.get("assets") or [], "name", "assets")
    require(data.get("maintenance") or [], "task", "maintenance")
    for a in data.get("assets") or []:
        bad = FORBIDDEN_KEYS & set(a)
        if bad:
            raise SecurityError(f"asset {a.get('name')}: field(s) {sorted(bad)} not accepted - "
                                "inventory only, no camera feeds/stream URLs/credentials")
        if a.get("type") is not None and a["type"] not in ASSET_TYPES:
            raise SecurityError(f"asset type must be one of {sorted(ASSET_TYPES)}")
        if a.get("status") is not None and a["status"] not in ASSET_STATUSES:
            raise SecurityError(f"asset status must be one of {sorted(ASSET_STATUSES)}")
        parse_date(a.get("installed"), "installed")
        parse_date(a.get("last_checked"), "last_checked")
        parse_date(a.get("battery_due"), "battery_due")
        parse_date(a.get("next_maintenance"), "next_maintenance")
        pct = num(a.get("battery_pct"), "battery_pct")
        if pct is not None and pct > 100:
            raise SecurityError("battery_pct must be 0-100")
    for run in data.get("checklist_runs") or []:
        parse_date(run.get("date"), "checklist date")
        items = run.get("items") or []
        if not isinstance(items, list):
            raise SecurityError("checklist_run items must be a list")
        for it in items:
            if not isinstance(it, dict) or not it.get("item"):
                raise SecurityError("each checklist item needs an 'item'")
    for i in data.get("incidents") or []:
        if not i.get("date"): raise SecurityError("each incident needs a 'date'")
        parse_date(i["date"], "incident date")
    for m in data.get("maintenance") or []:
        pos_int(m.get("interval_days"), "interval_days")
        parse_date(m.get("last_done"), "last_done"); parse_date(m.get("next_due"), "next_due")
    return data

def coverage(data, as_of):
    return {"as_of": as_of.isoformat(), "data_label": data.get("_label"),
            "camera_access": False, "feeds": "none - inventory/status register only",
            **{s: len(data.get(s) or []) for s in SECTIONS}}
