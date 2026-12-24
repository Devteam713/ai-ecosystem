"""CLI: python3 -m dbadmin <demo|add|list|schedule|restore|slowlog|capacity>
JSON on stdout. Exit 0 ok, 2 input error. No DB connections, ever."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import (DbError, add_backup, add_schema, add_stat, backup_schedule,
                   capacity, empty_store, load_query_log, load_store,
                   record_restore_test, save_store, slow_query_ranking)
from .secrets_guard import SecretRefused
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
DEFAULT_STORE = "dbadmin-store.json"
def _csv(v): return [x.strip() for x in (v or "").split(",") if x.strip()]
def _load_or_empty(path):
    return load_store(path) if Path(path).exists() else empty_store()

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="dbadmin", description="Schema/backup/restore registers, supplied query-log + capacity analysis. No DB connections.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="labeled synthetic sample")
    sp = sub.add_parser("add"); sp.add_argument("kind", choices=["schema", "backup", "stat"])
    sp.add_argument("--store", default=DEFAULT_STORE); sp.add_argument("--name"); sp.add_argument("--engine")
    sp.add_argument("--owner"); sp.add_argument("--tables", type=int); sp.add_argument("--schema")
    sp.add_argument("--interval-days", type=float); sp.add_argument("--last-backup")
    sp.add_argument("--retention-days", type=int); sp.add_argument("--location-ref")
    sp.add_argument("--date"); sp.add_argument("--size-gb", type=float); sp.add_argument("--rows", type=int)
    for name in ("list", "schedule"):
        sp = sub.add_parser(name); sp.add_argument("--store", default=DEFAULT_STORE)
        if name == "schedule": sp.add_argument("--today")
    sp = sub.add_parser("restore"); sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--schema", required=True); sp.add_argument("--pass", dest="passed", default="")
    sp.add_argument("--fail", dest="failed", default=""); sp.add_argument("--tester"); sp.add_argument("--date")
    sp = sub.add_parser("slowlog"); sp.add_argument("csv"); sp.add_argument("--top", type=int, default=10)
    sp = sub.add_parser("capacity"); sp.add_argument("--store", default=DEFAULT_STORE)
    sp.add_argument("--schema", required=True); sp.add_argument("--capacity-gb", type=float)
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            store = load_store(EXAMPLES / "synthetic_store.json")
            out = {"demo": True, "data_label": "SYNTHETIC SAMPLE DATA - generated records, not Erik's or any real database's records",
                   "schemas": store["schemas"], "backup_schedule": backup_schedule(store, today="2026-12-24"),
                   "restore_tests": store["restore_tests"],
                   "slow_queries": slow_query_ranking(load_query_log(EXAMPLES / "synthetic_query_log.csv")),
                   "capacity_orders": capacity(store, "orders", capacity_gb=100)}
        elif a.cmd == "add":
            store = _load_or_empty(a.store)
            if a.kind == "schema": out = add_schema(store, a.name, a.engine, a.owner, a.tables)
            elif a.kind == "backup": out = add_backup(store, a.schema, a.interval_days, a.last_backup, a.retention_days, a.location_ref)
            else: out = add_stat(store, a.schema, a.date, a.size_gb, a.rows)
            save_store(a.store, store)
        elif a.cmd == "list": out = load_store(a.store)
        elif a.cmd == "schedule": out = backup_schedule(load_store(a.store), today=a.today)
        elif a.cmd == "restore":
            store = _load_or_empty(a.store)
            out = record_restore_test(store, a.schema, _csv(a.passed), _csv(a.failed), a.tester, a.date)
            save_store(a.store, store)
        elif a.cmd == "slowlog": out = slow_query_ranking(load_query_log(a.csv), top=a.top)
        else: out = capacity(load_store(a.store), a.schema, a.capacity_gb)
    except (DbError, SecretRefused, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    print(json.dumps(out, indent=2)); return 0
