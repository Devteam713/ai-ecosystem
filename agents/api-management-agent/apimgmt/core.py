"""API Management core: registers/planning over SUPPLIED records only.

SAFETY: no live gateway/API calls, no infra changes. API keys are tracked
BY REFERENCE ONLY (a name/id in the operator's vault); secret-shaped values
are refused un-echoed. Missing data -> unavailable, never invented.
"""
from __future__ import annotations
import csv, json, math, re
from datetime import date, timedelta
from pathlib import Path
from .secrets_guard import scan_record, scan_value

class ApiError(ValueError): pass
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")
STATUSES = ("active", "deprecated", "sunset", "planned")

def empty_store(): return {"label": None, "endpoints": [], "keys": []}
def load_store(path):
    p = Path(path)
    if not p.exists(): raise ApiError(f"store not found: {path} (create one with `add`, or run `demo`)")
    try: data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e: raise ApiError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict): raise ApiError("store must be a JSON object")
    s = empty_store(); s.update({k: data.get(k, v) for k, v in s.items()}); return s
def save_store(path, store): Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
def _next_id(items, prefix):
    nums = [int(m.group(1)) for it in items if (m := re.match(rf"^{prefix}-(\d+)$", str(it.get("id", ""))))]
    return f"{prefix}-{(max(nums)+1) if nums else 1}"
def _req(v, name):
    if v is None or (isinstance(v, str) and not v.strip()): raise ApiError(f"{name} is required")
    return v
def _date(v, name):
    try: return date.fromisoformat(str(v))
    except ValueError: raise ApiError(f"{name} must be YYYY-MM-DD, got {v!r}")

def add_endpoint(store, method, path, version, owner=None, status="active",
                 deprecated_on=None, sunset_on=None, notes=""):
    method = str(_req(method, "method")).upper()
    if method not in METHODS: raise ApiError(f"method must be one of {METHODS}")
    _req(path, "path"); _req(version, "version")
    if status not in STATUSES: raise ApiError(f"status must be one of {STATUSES}")
    if deprecated_on: _date(deprecated_on, "deprecated_on")
    if sunset_on: _date(sunset_on, "sunset_on")
    if any(e["method"] == method and e["path"] == path and e["version"] == version for e in store["endpoints"]):
        raise ApiError(f"endpoint already registered: {method} {path} {version}")
    rec = {"id": _next_id(store["endpoints"], "EP"), "method": method, "path": path,
           "version": version, "owner": owner or "unavailable", "status": status,
           "deprecated_on": deprecated_on, "sunset_on": sunset_on, "notes": notes}
    scan_record(rec); store["endpoints"].append(rec); return rec

def deprecation_report(store, today=None, warn_days=90) -> dict:
    today = _date(today, "today") if today else date.today()
    items = []
    for e in store["endpoints"]:
        if e["status"] not in ("deprecated", "sunset") and not e.get("sunset_on"): continue
        days = (_date(e["sunset_on"], "sunset_on") - today).days if e.get("sunset_on") else None
        flag = ("past_sunset_still_listed" if days is not None and days < 0 and e["status"] != "sunset"
                else "sunset_within_warn_window" if days is not None and 0 <= days <= warn_days
                else e["status"])
        items.append({**e, "days_to_sunset": days if days is not None else "unavailable", "flag": flag})
    versions = sorted({e["version"] for e in store["endpoints"]})
    return {"as_of": today.isoformat(), "versions_in_use": versions,
            "endpoint_count": len(store["endpoints"]), "deprecations": items,
            "past_sunset": [i["id"] for i in items if i["flag"] == "past_sunset_still_listed"],
            "executed": False, "note": "register analysis only; nothing was deprecated or shut down"}

def rate_limit_plan(total_rps, clients, burst_factor=2.0, headroom_pct=20.0) -> dict:
    """Token-bucket style plan arithmetic. A plan, not an applied limit."""
    total_rps, clients = float(total_rps), int(clients)
    if total_rps <= 0 or clients <= 0: raise ApiError("total_rps and clients must be > 0")
    if burst_factor < 1: raise ApiError("burst_factor must be >= 1")
    if not 0 <= headroom_pct < 100: raise ApiError("headroom_pct must be in [0,100)")
    usable = total_rps * (1 - headroom_pct / 100)
    per_client = usable / clients
    return {"total_rps_capacity": total_rps, "clients": clients,
            "headroom_pct": headroom_pct, "usable_rps": round(usable, 2),
            "per_client_rps": round(per_client, 2),
            "per_client_burst_tokens": math.ceil(per_client * burst_factor),
            "burst_factor": burst_factor,
            "per_client_daily_quota_at_limit": int(per_client * 86400),
            "model": "even split of usable capacity; token bucket refill=per_client_rps, bucket=burst tokens",
            "executed": False, "note": "plan only - no gateway limit was applied"}

def add_key_ref(store, key_ref, owner, created_on, rotate_days=90, scope=None):
    """key_ref is a REFERENCE (vault name/id), never the key value."""
    _req(key_ref, "key_ref"); _req(owner, "owner"); _date(created_on, "created_on")
    scan_value(str(key_ref), where="key_ref")
    if rotate_days is None or float(rotate_days) <= 0: raise ApiError("rotate_days must be > 0")
    if any(k["key_ref"] == key_ref for k in store["keys"]): raise ApiError(f"key reference already tracked: {key_ref}")
    rec = {"id": _next_id(store["keys"], "KEY"), "key_ref": key_ref, "owner": owner,
           "created_on": created_on, "rotate_days": float(rotate_days),
           "scope": scope or "unavailable",
           "note": "reference only - the key value lives in the operator's vault, never here"}
    scan_record(rec); store["keys"].append(rec); return rec

def rotation_report(store, today=None) -> dict:
    today = _date(today, "today") if today else date.today()
    out = []
    for k in store["keys"]:
        due = _date(k["created_on"], "created_on") + timedelta(days=k["rotate_days"])
        out.append({**k, "rotation_due": due.isoformat(), "days_until_due": (due - today).days,
                    "status": "overdue" if due < today else "due_today" if due == today else "scheduled"})
    return {"as_of": today.isoformat(), "keys": out,
            "overdue": [k["id"] for k in out if k["status"] == "overdue"],
            "executed": False, "note": "no key was rotated or read; references and dates only"}

def load_usage_log(path) -> list[dict]:
    """CSV: endpoint,status,latency_ms[,count]. Supplied export only."""
    p = Path(path)
    if not p.is_file(): raise ApiError(f"usage log not found: {path}")
    with p.open(newline="", encoding="utf-8-sig") as f: rows = list(csv.DictReader(f))
    if not rows: raise ApiError("usage log has no data rows")
    cols = {c.strip().lower() for c in rows[0] if c}
    if not {"endpoint", "status", "latency_ms"} <= cols:
        raise ApiError("usage log needs columns: endpoint,status,latency_ms[,count]")
    out = []
    for i, r in enumerate(rows, 2):
        r = {(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in r.items()}
        scan_record(r, where=f"usage log row {i}")
        try:
            status = int(float(r["status"])); lat = float(r["latency_ms"])
            count = int(float(r["count"])) if r.get("count") else 1
        except ValueError: raise ApiError(f"row {i}: status/latency_ms/count must be numeric")
        if lat < 0 or count <= 0: raise ApiError(f"row {i}: latency_ms >= 0 and count > 0 required")
        out.append({"endpoint": r["endpoint"], "status": status, "latency_ms": lat, "count": count})
    return out

def usage_analytics(rows, top=10) -> dict:
    total = sum(r["count"] for r in rows)
    errors = sum(r["count"] for r in rows if r["status"] >= 400)
    server_errors = sum(r["count"] for r in rows if r["status"] >= 500)
    agg = {}
    for r in rows:
        a = agg.setdefault(r["endpoint"], {"endpoint": r["endpoint"], "requests": 0, "errors": 0, "_lat": 0.0})
        a["requests"] += r["count"]; a["_lat"] += r["latency_ms"] * r["count"]
        if r["status"] >= 400: a["errors"] += r["count"]
    eps = sorted(agg.values(), key=lambda a: -a["requests"])[:top]
    for a in eps:
        a["avg_latency_ms"] = round(a.pop("_lat") / a["requests"], 1)
        a["error_rate_pct"] = round(100 * a["errors"] / a["requests"], 1)
    return {"total_requests": total, "errors_4xx_5xx": errors, "server_errors_5xx": server_errors,
            "error_rate_pct": round(100 * errors / total, 2) if total else None,
            "avg_latency_ms": round(sum(r["latency_ms"] * r["count"] for r in rows) / total, 1) if total else None,
            "top_endpoints": eps,
            "note": "from supplied usage log only; no live API was called"}
