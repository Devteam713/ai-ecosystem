import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from edata.audit import audit_path_for, log_event, read_events
from edata.catalog import Catalog
from edata.demo import run_demo
from edata.pii import find_pii, mask_text, scan_column
from edata.profile import profile_dataset
from edata.quality import quality_report
from edata.query import parse_filter, query_dataset
from edata.readers import DataError, load_rows

EXAMPLES = ROOT / "examples"


class EdataTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)
        self.catalog_path = str(self.dir / "catalog.json")
        self.cat = Catalog.load(self.catalog_path)

    def tearDown(self):
        self.td.cleanup()

    def register_customers(self, **kw):
        return self.cat.register("sample_customers",
                                 str(EXAMPLES / "sample_customers.csv"),
                                 owner="erik", tags=["sample"], **kw)

    def test_catalog_register_list_persist_and_duplicate_refused(self):
        rec = self.register_customers()
        self.assertEqual(rec["format"], "csv")
        self.assertEqual(rec["access_policy"], "internal")
        with self.assertRaises(DataError):
            self.register_customers()
        reloaded = Catalog.load(self.catalog_path)
        self.assertEqual([d["name"] for d in reloaded.list_datasets()],
                         ["sample_customers"])
        self.assertGreaterEqual(reloaded.data["version"], 1)

    def test_restricted_access_policy_gate(self):
        self.cat.register("secret_ds", str(EXAMPLES / "sample_inventory.csv"),
                          owner="erik", access_policy="restricted")
        self.assertEqual(self.cat.check_access("secret_ds", "erik")["name"],
                         "secret_ds")
        with self.assertRaises(DataError):
            self.cat.check_access("secret_ds", "someone-else")

    def test_profile_types_stats_and_top_values(self):
        columns, rows = load_rows(str(EXAMPLES / "sample_customers.csv"))
        prof = profile_dataset("sample_customers", columns, rows)
        self.assertEqual(prof["row_count"], 10)
        age = prof["columns"]["age"]
        self.assertEqual(age["type"], "integer")
        self.assertEqual(age["null_count"], 1)
        self.assertEqual(age["min"], -5.0)
        self.assertEqual(age["max"], 999.0)
        self.assertEqual(prof["columns"]["status"]["top_values"][0],
                         {"value": "active", "count": 5})
        self.assertEqual(prof["columns"]["customer_id"]["distinct"], 9)

    def test_pii_shapes_flagged_and_never_raw_in_profile(self):
        columns, rows = load_rows(str(EXAMPLES / "sample_customers.csv"))
        prof = profile_dataset("sample_customers", columns, rows)
        self.assertEqual(prof["pii_flagged_columns"],
                         {"email": {"email": 8}, "phone": {"phone": 8},
                          "ssn_shape": {"ssn": 3}, "card_shape": {"card": 2}})
        blob = json.dumps(prof)
        for raw in ("ada.sample@example.com", "555-010-1001", "123-45-6789",
                    "4111-1111-1111-1111"):
            self.assertNotIn(raw, blob)
        self.assertIn("a***@example.com", blob)
        self.assertIn("***-**-6789", blob)

    def test_pii_detection_units(self):
        self.assertIn("email", find_pii("x a.b@example.org y"))
        self.assertIn("card", find_pii("4111 1111 1111 1111"))
        self.assertNotIn("card", find_pii("4111 1111 1111 1112"))  # Luhn fails
        self.assertEqual(find_pii("plain-id-12345"), {})
        self.assertEqual(mask_text("call 555-010-1001"), "call ***-***-1001")
        scan = scan_column(["a@example.com", None, "none"])
        self.assertEqual(scan["counts"], {"email": 1})
        self.assertEqual(scan["rows_flagged"], 1)

    def test_quality_checks_score_and_rules(self):
        columns, rows = load_rows(str(EXAMPLES / "sample_customers.csv"))
        rules = json.loads((EXAMPLES / "sample_rules.json").read_text())
        rep = quality_report("sample_customers",
                             str(EXAMPLES / "sample_customers.csv"),
                             columns, rows, rules=rules, key="customer_id",
                             sla_hours=24 * 365)
        self.assertFalse(rep["passed"])
        by_name = {c["name"]: c for c in rep["checks"]}
        self.assertEqual(by_name["duplicates_exact"]["detail"]["duplicate_rows"], 1)
        self.assertEqual(by_name["duplicates_key:customer_id"]["detail"]["duplicate_keys"], 1)
        self.assertEqual(by_name["rule:range:age"]["detail"]["violations"], 3)
        self.assertEqual(by_name["rule:allowed_values:status"]["detail"]["violations"], 2)
        self.assertEqual(by_name["rule:format:email"]["detail"]["violations"], 1)
        self.assertEqual(by_name["freshness"]["status"], "pass")
        self.assertTrue(0 < rep["quality_score"] < 100)
        self.assertNotIn("ada.sample@example.com", json.dumps(rep))

    def test_quality_freshness_sla_and_clean_dataset(self):
        columns, rows = load_rows(str(EXAMPLES / "sample_inventory.csv"))
        path = str(EXAMPLES / "sample_inventory.csv")
        stale = quality_report("inv", path, columns, rows, sla_hours=0.0001,
                               now=time.time() + 3600)
        fresh_check = [c for c in stale["checks"] if c["name"] == "freshness"][0]
        self.assertEqual(fresh_check["status"], "fail")
        clean = quality_report("inv", path, columns, rows, key="sku")
        self.assertTrue(clean["passed"])
        self.assertEqual(clean["quality_score"], 100.0)
        skipped = [c for c in clean["checks"] if c["name"] == "freshness"][0]
        self.assertEqual(skipped["status"], "skipped")

    def test_lineage_upstream_downstream(self):
        self.cat.add_lineage("raw", "clean", "cleaned")
        self.cat.add_lineage("cleaned", "join", "mart")
        self.cat.add_lineage("other", "join", "mart")
        lin = Catalog.load(self.catalog_path).lineage("mart")
        self.assertEqual(set(lin["upstream"]), {"cleaned", "other", "raw"})
        self.assertEqual(set(self.cat.lineage("raw")["downstream"]),
                         {"cleaned", "mart"})

    def test_query_csv_filters_select_limit_and_masking(self):
        rec = self.register_customers()
        res = query_dataset(rec, filters=[parse_filter("status = active"),
                                          parse_filter("age >= 40")],
                            select=["customer_id", "age"], limit=2,
                            order_by="age", desc=True)
        self.assertEqual([r["customer_id"] for r in res["rows"]], ["C007", "C009"])
        masked = query_dataset(rec, filters=[("customer_id", "=", "C001")],
                               select=["email"], mask_pii=True)
        self.assertEqual(masked["rows"], [{"email": "a***@example.com"}])

    def test_query_injection_is_literal_and_columns_allowlisted(self):
        rec = self.register_customers()
        res = query_dataset(rec, filters=[("name", "=", "x' OR '1'='1")])
        self.assertEqual(res["returned"], 0)
        with self.assertRaises(DataError):
            query_dataset(rec, filters=[("name; DROP TABLE x", "=", "y")])
        with self.assertRaises(DataError):
            query_dataset(rec, filters=[("name", "regexp", "y")])
        with self.assertRaises(DataError):
            parse_filter("name ~~ y")

    def test_query_sqlite_parameterized(self):
        db = self.dir / "t.db"
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE items (id INTEGER, label TEXT, price REAL)")
        con.executemany("INSERT INTO items VALUES (?,?,?)",
                        [(1, "a", 10.0), (2, "b", 99.5), (3, "c", 50.0)])
        con.commit(); con.close()
        rec = self.cat.register("items", str(db), table="items")
        res = query_dataset(rec, filters=[("price", ">", "40")],
                            order_by="price", desc=True)
        self.assertEqual([r["id"] for r in res["rows"]], [2, 3])
        inj = query_dataset(rec, filters=[("label", "=", "' OR 1=1 --")])
        self.assertEqual(inj["returned"], 0)

    def test_json_dataset_and_audit_log(self):
        rec = self.cat.register("sample_orders",
                                str(EXAMPLES / "sample_orders.json"))
        columns, rows = load_rows(rec["path"], rec["format"])
        self.assertEqual(len(rows), 6)
        self.assertIn("amount", columns)
        audit = audit_path_for(self.catalog_path)
        log_event(audit, "erik", "register", "sample_orders")
        log_event(audit, "erik", "query", "sample_orders",
                  {"filters": [{"column": "amount", "op": ">="}], "returned": 3})
        events = read_events(audit)
        self.assertEqual([e["action"] for e in events], ["register", "query"])
        self.assertEqual(events[1]["actor"], "erik")
        self.assertIn("at", events[0])

    def test_cli_end_to_end(self):
        env = {**os.environ, "PYTHONPATH": str(ROOT)}
        def run(*args):
            return subprocess.run(
                [sys.executable, "-m", "edata", "--catalog", self.catalog_path,
                 "--actor", "erik", *args],
                capture_output=True, text=True, cwd=self.dir, env=env)
        r = run("register", "sample_customers",
                str(EXAMPLES / "sample_customers.csv"), "--owner", "erik",
                "--tag", "sample")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("list")
        self.assertEqual(json.loads(r.stdout)["datasets"][0]["name"],
                         "sample_customers")
        r = run("profile", "sample_customers")
        self.assertEqual(json.loads(r.stdout)["row_count"], 10)
        self.assertNotIn("123-45-6789", r.stdout)
        r = run("quality", "sample_customers", "--key", "customer_id",
                "--rules-file", str(EXAMPLES / "sample_rules.json"))
        self.assertEqual(r.returncode, 1)  # planted issues fail checks
        self.assertFalse(json.loads(r.stdout)["passed"])
        r = run("lineage", "add", "sample_customers", "--transform", "clean",
                "--output", "customers_clean")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("lineage", "show", "customers_clean")
        self.assertEqual(json.loads(r.stdout)["upstream"], ["sample_customers"])
        r = run("query", "sample_customers", "--where", "status = active",
                "--columns", "customer_id,status", "--format", "table")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("C001", r.stdout)
        r = run("audit")
        actions = [e["action"] for e in json.loads(r.stdout)["events"]]
        self.assertEqual(actions, ["register", "catalog_list", "profile",
                                   "quality", "lineage_add", "lineage_show",
                                   "query"])
        r = run("query", "nope")
        self.assertEqual(r.returncode, 2)
        self.assertIn("error:", r.stderr)

    def test_demo_real_numbers_and_no_raw_pii(self):
        demo = run_demo()
        self.assertEqual(demo["customers_profile"]["row_count"], 10)
        self.assertEqual(demo["customers_profile"]["pii_flagged_columns"]["email"],
                         {"email": 8})
        self.assertFalse(demo["customers_quality"]["passed"])
        self.assertEqual(demo["sqlite_query_amount_gte_100"]["returned"], 3)
        self.assertEqual(demo["masked_query_sample"][0]["ssn_shape"], "***-**-6789")
        blob = json.dumps(demo)
        for raw in ("ada.sample@example.com", "123-45-6789", "4111-1111"):
            self.assertNotIn(raw, blob)

    def test_langchain_tools_plain_functions_mask_pii(self):
        os.environ["EDATA_CATALOG"] = self.catalog_path
        os.environ["EDATA_ACTOR"] = "erik"
        import importlib
        import edata.langchain_tools as lt
        lt = importlib.reload(lt)
        self.register_customers()
        listed = json.loads(lt.catalog_list())
        self.assertEqual(listed["datasets"][0]["name"], "sample_customers")
        prof = json.loads(lt.profile_dataset("sample_customers"))
        self.assertEqual(prof["pii_flagged_columns"]["ssn_shape"], {"ssn": 3})
        qual = json.loads(lt.quality_report("sample_customers",
                                            key="customer_id"))
        self.assertFalse(qual["passed"])
        res = json.loads(lt.query_dataset("sample_customers",
                                          where="customer_id = C001"))
        self.assertNotIn("ada.sample@example.com", json.dumps(res))
        self.assertIn("a***@example.com", json.dumps(res))
        self.assertIn("NEVER output raw PII", lt.SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
