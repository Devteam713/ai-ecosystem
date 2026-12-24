"""Demo over the labeled sample datasets in examples/. Real numbers,
computed live in a temp catalog; nothing here is production data."""
from __future__ import annotations

import json
import sqlite3
import tempfile
from pathlib import Path

from .audit import audit_path_for, log_event, read_events
from .catalog import Catalog
from .profile import profile_dataset
from .quality import quality_report
from .query import query_dataset
from .readers import load_rows

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def run_demo() -> dict:
    with tempfile.TemporaryDirectory() as td:
        catalog_path = str(Path(td) / "catalog.json")
        audit = audit_path_for(catalog_path)
        cat = Catalog.load(catalog_path)
        cat.register("sample_customers", str(EXAMPLES / "sample_customers.csv"),
                     owner="demo", tags=["sample", "pii-shapes"],
                     description="SAMPLE data with planted PII shapes + quality issues")
        cat.register("sample_orders", str(EXAMPLES / "sample_orders.json"),
                     owner="demo", tags=["sample"])
        cat.register("sample_inventory", str(EXAMPLES / "sample_inventory.csv"),
                     owner="demo", tags=["sample"])
        for name in ("sample_customers", "sample_orders", "sample_inventory"):
            log_event(audit, "demo", "register", name)

        # SQLite proof: build a temp DB from the sample orders, query it
        # through the parameterized path.
        _, orders = load_rows(str(EXAMPLES / "sample_orders.json"))
        db = Path(td) / "sample_orders.db"
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE orders (order_id TEXT, customer_id TEXT, "
                    "amount REAL, status TEXT, ordered_on TEXT)")
        con.executemany("INSERT INTO orders VALUES (?,?,?,?,?)",
                        [(o["order_id"], o["customer_id"], o["amount"],
                          o["status"], o["ordered_on"]) for o in orders])
        con.commit()
        con.close()
        cat.register("sample_orders_sqlite", str(db), owner="demo",
                     tags=["sample"], table="orders")
        log_event(audit, "demo", "register", "sample_orders_sqlite")

        cat.add_lineage("sample_customers", "clean_and_mask", "customers_clean",
                        note="demo edge; output is illustrative, not a real dataset")
        cat.add_lineage("customers_clean", "join_orders", "customer_orders",
                        note="demo edge")
        cat.add_lineage("sample_orders", "join_orders", "customer_orders",
                        note="demo edge")
        log_event(audit, "demo", "lineage_add", "customer_orders")

        rec = cat.get("sample_customers")
        columns, rows = load_rows(rec["path"], rec["format"])
        profile = profile_dataset("sample_customers", columns, rows)
        log_event(audit, "demo", "profile", "sample_customers",
                  {"rows": len(rows)})
        rules = json.loads((EXAMPLES / "sample_rules.json").read_text())
        quality = quality_report("sample_customers", rec["path"], columns, rows,
                                 rules=rules, key="customer_id", sla_hours=24 * 365)
        log_event(audit, "demo", "quality", "sample_customers",
                  {"score": quality["quality_score"], "passed": quality["passed"]})

        big_orders = query_dataset(cat.get("sample_orders_sqlite"),
                                   filters=[("amount", ">=", "100")],
                                   order_by="amount", desc=True)
        log_event(audit, "demo", "query", "sample_orders_sqlite",
                  {"filters": big_orders["filters"],
                   "returned": big_orders["returned"]})
        masked = query_dataset(rec, filters=[("customer_id", "=", "C001")],
                               select=["customer_id", "email", "ssn_shape"],
                               mask_pii=True)
        log_event(audit, "demo", "query", "sample_customers",
                  {"filters": masked["filters"], "returned": masked["returned"],
                   "pii_masked": True})

        return {
            "demo": "labeled sample data only (examples/); numbers computed live",
            "datasets_registered": [d["name"] for d in cat.list_datasets()],
            "customers_profile": {
                "row_count": profile["row_count"],
                "column_count": profile["column_count"],
                "age": {k: profile["columns"]["age"][k]
                        for k in ("type", "null_count", "min", "max", "mean")},
                "pii_flagged_columns": profile["pii_flagged_columns"],
            },
            "customers_quality": {
                "quality_score": quality["quality_score"],
                "passed": quality["passed"],
                "checks": [{"name": c["name"], "status": c["status"],
                            "detail": c["detail"]} for c in quality["checks"]],
            },
            "lineage_customer_orders": cat.lineage("customer_orders"),
            "sqlite_query_amount_gte_100": {
                "returned": big_orders["returned"],
                "order_ids": [r["order_id"] for r in big_orders["rows"]],
            },
            "masked_query_sample": masked["rows"],
            "audit_events": len(read_events(audit, limit=0)),
        }
