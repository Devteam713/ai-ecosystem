"""Database Admin core: registers and analysis over SUPPLIED records only.

SAFETY: no database connections, no credentials, no infra changes, no
backup/restore execution. Schedules/checklists record operator-reported
state; slow-query and capacity math uses supplied logs/stats only.
Missing data -> unavailable, never invented.
"""
from __future__ import annotations
import csv, json, re
from datetime import date, timedelta
from pathlib import Path
from .secrets_guard import scan_record

class DbError(ValueError): pass
RESTORE_STEPS = ("backup_located", "restore_to_isolated_target", "integrity_check",
                 "row_count_spot_check", "app_smoke_test", "cleanup_target")
REQUIRED_RESTORE = RESTORE_STEPS[:4]

def empty_store(): return {"label": None, "schemas": [], "backups": [], "restore_tests": [], "stats": []}
def load_store(path):
    p = Path(path)
    if not p.exists(): raise DbError(f"store not found: {path} (create one with `add`, or run `demo`)")
    try: data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e: raise DbError(f"invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict): raise DbError("store must be a JSON object")
    s = empty_store(); s.update({k: data.get(k, v) for k, v in s.items()}); return s
def save_store(path, store): Path(path).write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
def _next_id(items, prefix):
    nums = [int(m.group(1)) for it in items if (m := re.match(rf"^{prefix}-(\d+)$", str(it.get("id", ""))))]
    return f"{prefix}-{(max(nums)+1) if nums else 1}"
def _req(v, name):
    if v is None or (isinstance(v, str) and not v.strip()): raise DbError(f"{name} is required")
    return v
def _date(v, name):
    try: return date.fromisoformat(str(v))
    except ValueError: raise DbError(f"{name} must be YYYY-MM-DD, got {v!r}")

def add_schema(store, name, engine, owner=None, tables=None, notes=""):
    _req(name, "name"); _req(engine, "engine")
    if any(s["name"] == name for s in store["schemas"]): raise DbError(f"schema already registered: {name}")
    rec = {"id": _next_id(store["schemas"], "SCH"), "name": name, "engine": engine,
           "owner": owner or "unavailable", "tables": tables if tables is not None else "unavailable",
           "notes": notes}
    scan_record(rec); store["schemas"].append(rec); return rec

def add_backup(store, schema, interval_days, last_backup=None, retention_days=None, location_ref=None):
    _req(schema, "schema")
    if interval_days is None or float(interval_days) <= 0: raise DbError("interval_days must be > 0")
    if last_backup: _date(last_backup, "last_backup")
    rec = {"id": _next_id(store["backups"], "BAK"), "schema": schema,
           "interval_days": float(interval_days), "last_backup": last_backup,
           "retention_days": retention_days, "location_ref": location_ref or "unavailable",
           "note": "location is a reference only; no credentials, no connection"}
    scan_record(rec); store["backups"].append(rec); return rec

def backup_schedule(store, today=None) -> dict:
    today = _date(today, "today") if today else date.today()
    out = []
    for b in store["backups"]:
        if not b.get("last_backup"):
            out.append({**b, "next_due": "unavailable", "status": "unknown_no_last_backup_recorded"}); continue
        due = _date(b["last_backup"], "last_backup") + timedelta(days=b["interval_days"])
        out.append({**b, "next_due": due.isoformat(),
                    "status": "overdue" if due < today else "due_today" if due == today else "scheduled",
                    "days_until_due": (due - today).days})
    return {"as_of": today.isoformat(), "backups": out,
            "overdue": [b["id"] for b in out if b["status"] == "overdue"],
            "executed": False, "note": "schedule computed from recorded dates; no backup was run"}

def record_restore_test(store, schema, passed, failed=None, tester=None, on=None):
    _req(schema, "schema"); passed, failed = list(passed or []), list(failed or [])
    unknown = [s for s in passed + failed if s not in RESTORE_STEPS]
    if unknown: raise DbError(f"unknown restore steps: {unknown} (valid: {list(RESTORE_STEPS)})")
    blockers = [s for s in REQUIRED_RESTORE if s not in passed]
    rec = {"id": _next_id(store["restore_tests"], "RST"), "schema": schema,
           "date": on or date.today().isoformat(), "tester": tester or "unavailable",
           "passed": passed, "failed": failed,
           "result": "PASS" if not blockers and not failed else "FAIL",
           "blockers": blockers, "executed": False,
           "note": "records operator-reported checklist results; this agent ran no restore"}
    scan_record(rec); store["restore_tests"].append(rec); return rec

def load_query_log(path) -> list[dict]:
    """CSV: query,duration_ms[,calls,rows_examined]. Supplied export only."""
    p = Path(path)
    if not p.is_file(): raise DbError(f"query log not found: {path}")
    with p.open(newline="", encoding="utf-8-sig") as f: rows = list(csv.DictReader(f))
    if not rows: raise DbError("query log has no data rows")
    cols = {c.strip().lower() for c in rows[0] if c}
    if not {"query", "duration_ms"} <= cols: raise DbError("query log needs columns: query,duration_ms[,calls]")
    out = []
    for i, r in enumerate(rows, 2):
        r = {(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in r.items()}
        scan_record(r, where=f"query log row {i}")
        try:
            dur = float(r["duration_ms"]); calls = int(float(r["calls"])) if r.get("calls") else 1
        except ValueError: raise DbError(f"row {i}: duration_ms/calls must be numeric")
        if dur < 0 or calls <= 0: raise DbError(f"row {i}: duration_ms >= 0 and calls > 0 required")
        out.append({"query": r["query"], "duration_ms": dur, "calls": calls})
    return out

def slow_query_ranking(rows, top=10) -> dict:
    agg = {}
    for r in rows:
        a = agg.setdefault(r["query"], {"query": r["query"], "calls": 0, "total_ms": 0.0, "max_ms": 0.0})
        # duration_ms is per-call average when calls>1 in the export, else single duration
        a["calls"] += r["calls"]; a["total_ms"] += r["duration_ms"] * r["calls"]
        a["max_ms"] = max(a["max_ms"], r["duration_ms"])
    ranked = sorted(agg.values(), key=lambda a: -a["total_ms"])[:top]
    for a in ranked:
        a["total_ms"] = round(a["total_ms"], 1); a["avg_ms"] = round(a["total_ms"] / a["calls"], 1)
    total = round(sum(a["total_ms"] for a in agg.values()), 1)
    return {"distinct_queries": len(agg), "total_ms_all": total, "slowest_by_total_time": ranked,
            "note": "ranked by total time (avg x calls) from supplied log; no database was queried"}

def add_stat(store, schema, on, size_gb, rows=None):
    _req(schema, "schema"); _date(on, "date")
    if size_gb is None or float(size_gb) < 0: raise DbError("size_gb must be >= 0")
    rec = {"id": _next_id(store["stats"], "STAT"), "schema": schema, "date": on,
           "size_gb": float(size_gb), "rows": rows if rows is not None else "unavailable"}
    scan_record(rec); store["stats"].append(rec); return rec

def capacity(store, schema, capacity_gb=None) -> dict:
    pts = sorted([s for s in store["stats"] if s["schema"] == schema], key=lambda s: s["date"])
    if len(pts) < 2:
        return {"schema": schema, "status": "unavailable",
                "reason": "need at least 2 supplied stats snapshots to compute growth", "snapshots": pts}
    d0, d1 = _date(pts[0]["date"], "date"), _date(pts[-1]["date"], "date")
    days = (d1 - d0).days
    if days <= 0: return {"schema": schema, "status": "unavailable", "reason": "snapshots span 0 days", "snapshots": pts}
    growth = round(pts[-1]["size_gb"] - pts[0]["size_gb"], 3)
    per_day = growth / days
    out = {"schema": schema, "status": "ok", "snapshots": pts, "span_days": days,
           "growth_gb": growth, "growth_gb_per_day": round(per_day, 4),
           "current_size_gb": pts[-1]["size_gb"]}
    if capacity_gb is None:
        out["days_to_capacity"] = "unavailable (no capacity_gb supplied)"
    elif per_day <= 0:
        out["days_to_capacity"] = "unavailable (not growing in supplied snapshots)"
    else:
        remaining = float(capacity_gb) - pts[-1]["size_gb"]
        out["capacity_gb"] = float(capacity_gb)
        out["days_to_capacity"] = round(remaining / per_day, 1) if remaining > 0 else 0
        out["projected_full_date"] = (d1 + timedelta(days=max(remaining, 0) / per_day)).isoformat() if remaining > 0 else d1.isoformat()
        out["projection_label"] = "linear extrapolation of supplied snapshots only - not a forecast guarantee"
    return out
