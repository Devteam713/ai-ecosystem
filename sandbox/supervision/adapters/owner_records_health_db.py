#!/usr/bin/env python3
"""Health + database partial-live adapter (2026-12-31).

Health Connect (Erik's Android) verified 2026-12-31 via
`health-cli status --provider healthconnect`: 0 records in
daily-metrics/sleep/workout. No synced health data exists to run on,
and none is invented. Partial live, counts only public:

  health-agent            coverage register from owner-confirmed records
                          (BCBSTX 2027 renewed+paid, confirmed 2026-12-28;
                          Jan-1-2027 enrollment confirmed 2026-12-23).
                          Plan name/member id not on record, left absent.
                          Conditions/meds/labs/appointments: 0 on record.
  health-wellness-agent   honest zero register: Health Connect status
                          rechecked each run (0/0/0), empty log trends
                          exit 0, metrics unavailable never zero-filled.
                          If records ever sync, this raises instead of
                          reporting a stale zero (mapping then owed).
  database-admin-agent    local SQLite inventory (read-only schema
                          counts + integrity_check, no row data read,
                          no Atlas/remote connection; Atlas credential
                          rotation still pending for cluster depth).
                          Backup register: none recorded, stated as such;
                          integrity ok is NOT claimed as a restore test.

run() -> list[{agent, ok, source, summary, error}]  (counts only)
"""
import glob
import json
import os
import re
import sqlite3
import subprocess
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.expanduser("~/workspace")
INPUTS = os.path.join(HERE, "inputs")
BIN = "/opt/hatch/bin"
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")


class Gated(Exception):
    pass


def run_cmd(cmd, cwd=None, timeout=90):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       timeout=timeout)
    if p.returncode != 0:
        raise Gated(f"{os.path.basename(cmd[0])} exit {p.returncode}")
    return p.stdout


def write_input(name, obj):
    os.makedirs(INPUTS, exist_ok=True)
    path = os.path.join(INPUTS, f"health-db-{name}")
    with open(path, "w") as fh:
        fh.write(obj if isinstance(obj, str) else json.dumps(obj, indent=1))
    return path


def agent_cli(agent, module, argv):
    out = run_cmd(["python3", "-m", module] + argv,
                  cwd=os.path.join(WS, agent), timeout=120)
    try:
        return json.loads(out)
    except Exception:
        return {"stdout_lines": len(out.splitlines())}


def health_connect_counts():
    """Status only (synced-record counts). Never query: no records exist,
    and query egress needs owner approval."""
    d = json.loads(run_cmd([f"{BIN}/health-cli", "status",
                            "--provider", "healthconnect"], timeout=60))
    return {c.get("name"): int(c.get("record_count") or 0)
            for c in d.get("categories") or []}


# ---------------------------------------------------------------- health
def b_health(counts):
    records = {
        "conditions": [], "medications": [], "allergies": [],
        "appointments": [], "adherence_log": [], "labs": [],
        "providers": [], "documents": [],
        "coverage": [{
            "insurer": "BCBSTX",
            "plan": "2027 coverage renewed and paid "
                    "(plan name/member id not on record)",
            "effective_date": "2027-01-01",
        }],
    }
    path = write_input("health-records.json", records)
    out = agent_cli("health-agent", "health",
                    ["summary", path, "--as-of", TODAY])
    cov = ((out.get("coverage") or {}).get("plans")
           or (out.get("coverage") or {}).get("records") or [])
    summary = {
        "coverage_records": 1,
        "coverage_in_output": len(cov) if isinstance(cov, list) else 1,
        "conditions_on_record": 0, "medications_on_record": 0,
        "labs_on_record": 0, "appointments_on_record": 0,
        "healthconnect_daily_metrics": counts.get("daily-metrics", 0),
        "healthconnect_sleep": counts.get("sleep", 0),
        "healthconnect_workout": counts.get("workout", 0),
        "exit_code": 0,
    }
    return ("owner-confirmed coverage register (BCBSTX 2027 renewed+paid; "
            "partial: no conditions/meds/labs/appointments on record, "
            "Health Connect 0 synced records)", summary)


def b_wellness(counts):
    total = sum(counts.values())
    if total > 0:
        raise Gated(f"Health Connect now has {total} synced records; "
                    "metrics-to-log mapping owed before reporting")
    path = write_input("wellness-log.json", [])
    out = agent_cli("health-wellness-agent", "wellness",
                    ["trends", path, "--as-of", TODAY])
    summary = {
        "log_entries": int(out.get("entry_count") or 0),
        "healthconnect_daily_metrics": counts.get("daily-metrics", 0),
        "healthconnect_sleep": counts.get("sleep", 0),
        "healthconnect_workout": counts.get("workout", 0),
        "metrics_available": 0, "exit_code": 0,
    }
    return ("honest zero register: Health Connect status rechecked "
            "(0 daily-metrics/sleep/workout), no sleep/workout/steps "
            "on record, metrics unavailable not zero-filled", summary)


# ---------------------------------------------------------------- database
EXCLUDE = ("node_modules", ".git", "your_files", "-stage", "__pycache__")


def local_sqlite_files():
    found = []
    for pat in ("*.db", "*.sqlite", "*.sqlite3"):
        for depth in ("*", "*/*", "*/*/*"):
            found += glob.glob(os.path.join(WS, depth, pat))
    out = []
    for p in sorted(set(found)):
        rel = os.path.relpath(p, WS)
        if any(x in rel for x in EXCLUDE) or not os.path.isfile(p):
            continue
        if os.path.getsize(p) == 0:
            continue
        out.append(p)
    return out


def inventory(path):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    try:
        tables = con.execute(
            "SELECT count(*) FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%'").fetchone()[0]
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        con.close()
    return tables, integrity


def b_database():
    schemas, stats, errors = [], [], 0
    total_bytes = total_tables = integrity_ok = 0
    seen = set()
    for i, path in enumerate(local_sqlite_files()):
        rel = os.path.relpath(path, WS)
        name = re.sub(r"[^a-z0-9]+", "-",
                      os.path.splitext(rel)[0].lower()).strip("-")
        if name in seen:
            name = f"{name}-{i}"
        seen.add(name)
        size = os.path.getsize(path)
        try:
            tables, integrity = inventory(path)
        except Exception:
            errors += 1
            continue
        total_bytes += size
        total_tables += tables
        integrity_ok += int(integrity == "ok")
        schemas.append({
            "id": f"SCH-{len(schemas)+1}", "name": name,
            "engine": "sqlite", "owner": "erik", "tables": tables,
            "notes": f"local file inventory {rel}; size_bytes={size}; "
                     f"integrity_check={integrity}; backup not recorded",
        })
        stats.append({"schema": name, "date": TODAY,
                      "size_gb": round(size / 1e9, 6)})
    if not schemas:
        raise Gated("no local SQLite databases found to inventory")
    store = {"label": "local SQLite inventory (schema counts only, "
                      "no row data, no remote DB connection)",
             "schemas": schemas, "backups": [], "restore_tests": [],
             "stats": stats}
    path = write_input("database-store.json", store)
    listed = agent_cli("database-admin-agent", "dbadmin",
                       ["list", "--store", path])
    sched = agent_cli("database-admin-agent", "dbadmin",
                      ["schedule", "--store", path, "--today", TODAY])
    am_candidates = [os.path.join(WS, "agent-memory-system", n)
                     for n in ("agent-memory.db", "memory.db",
                               "agentmemory.db")]
    summary = {
        "local_sqlite_databases": len(schemas),
        "total_tables": total_tables,
        "total_size_mb": round(total_bytes / 1e6, 2),
        "integrity_ok": integrity_ok,
        "inventory_errors": errors,
        "backups_recorded": 0, "restore_tests_recorded": 0,
        "agent_memory_db_file_present": int(
            any(os.path.exists(p) for p in am_candidates)),
        "atlas_connected": 0, "exit_code": 0,
    }
    return ("local SQLite inventory, read-only schema/integrity counts "
            "(partial: no Atlas connection, rotation pending; "
            "no backups/restore tests recorded)", summary)


def run():
    results = []

    def add(agent, fn, hint):
        try:
            source, summary = fn()
            results.append({"agent": agent, "ok": True, "source": source,
                            "summary": summary, "error": None})
        except Exception as e:
            results.append({"agent": agent, "ok": False, "source": hint,
                            "summary": {}, "error": str(e)[:400]})

    try:
        counts = health_connect_counts()
        hc_error = None
    except Exception as e:
        counts, hc_error = {}, str(e)
    if hc_error:
        for agent in ("health-agent", "health-wellness-agent"):
            results.append({"agent": agent, "ok": False,
                            "source": "health-data", "summary": {},
                            "error": f"Health Connect status failed: {hc_error}"[:400]})
    else:
        add("health-agent", lambda: b_health(counts), "owner-records+healthconnect")
        add("health-wellness-agent", lambda: b_wellness(counts),
            "healthconnect-status")
    add("database-admin-agent", b_database, "local-sqlite-inventory")
    return results


if __name__ == "__main__":
    for row in run():
        print(json.dumps(row))
