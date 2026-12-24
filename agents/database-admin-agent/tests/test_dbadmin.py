import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dbadmin.core import (DbError, add_backup, add_schema, add_stat,
                          backup_schedule, capacity, empty_store,
                          load_query_log, load_store, record_restore_test,
                          slow_query_ranking)
from dbadmin.secrets_guard import SecretRefused
STORE = ROOT / "examples/synthetic_store.json"

class DbAdmin(unittest.TestCase):
    def setUp(self): self.store = load_store(STORE)
    def test_backup_schedule_overdue(self):
        s = backup_schedule(self.store, today="2026-12-24")
        by = {b["id"]: b for b in s["backups"]}
        self.assertEqual(by["BAK-1"]["status"], "due_today")      # 12-23 + 1d
        self.assertEqual(by["BAK-2"]["status"], "overdue")        # 12-10 + 7d
        self.assertEqual(s["overdue"], ["BAK-2"]); self.assertFalse(s["executed"])
    def test_backup_no_last_backup_unknown(self):
        st = empty_store(); add_backup(st, "x", 7)
        self.assertEqual(backup_schedule(st)["backups"][0]["status"], "unknown_no_last_backup_recorded")
    def test_restore_test_pass_fail(self):
        st = empty_store()
        ok = record_restore_test(st, "orders", ["backup_located", "restore_to_isolated_target",
                                                "integrity_check", "row_count_spot_check"], tester="t")
        self.assertEqual(ok["result"], "PASS"); self.assertFalse(ok["executed"])
        bad = record_restore_test(st, "orders", ["backup_located"])
        self.assertEqual(bad["result"], "FAIL"); self.assertIn("integrity_check", bad["blockers"])
        with self.assertRaises(DbError): record_restore_test(st, "orders", ["bogus_step"])
    def test_slow_query_ranking(self):
        q = slow_query_ranking(load_query_log(ROOT / "examples/synthetic_query_log.csv"))
        self.assertEqual(q["total_ms_all"], 126000.0)
        self.assertEqual(q["slowest_by_total_time"][0]["total_ms"], 60000.0)
        self.assertEqual(q["slowest_by_total_time"][0]["avg_ms"], 120.0)
    def test_capacity_growth_and_projection(self):
        c = capacity(self.store, "orders", capacity_gb=100)
        self.assertEqual(c["growth_gb"], 6.0); self.assertEqual(c["growth_gb_per_day"], 0.2)
        self.assertEqual(c["days_to_capacity"], 270.0)  # (100-46)/0.2
        self.assertIn("linear", c["projection_label"])
    def test_capacity_unavailable_cases(self):
        self.assertEqual(capacity(self.store, "analytics")["status"], "unavailable")
        self.assertIn("unavailable", capacity(self.store, "orders")["days_to_capacity"])
    def test_register_validation_and_duplicates(self):
        st = empty_store(); add_schema(st, "orders", "postgres")
        with self.assertRaises(DbError): add_schema(st, "orders", "postgres")
        with self.assertRaises(DbError): add_backup(st, "orders", 0)
        with self.assertRaises(DbError): add_stat(st, "orders", "not-a-date", 5)
    def test_secret_refused_un_echoed(self):
        st = empty_store(); secret = "AKIA" + "B" * 16
        with self.assertRaises(SecretRefused) as ctx:
            add_backup(st, "orders", 1, location_ref=secret)
        self.assertNotIn(secret, str(ctx.exception)); self.assertEqual(st["backups"], [])
    def test_query_log_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "q.csv"; p.write_text("query,duration_ms\nSELECT 1,abc\n")
            with self.assertRaises(DbError): load_query_log(p)
            p.write_text("foo,bar\n1,2\n")
            with self.assertRaises(DbError): load_query_log(p)
    def test_cli_demo_and_roundtrip(self):
        r = subprocess.run([sys.executable, "-m", "dbadmin", "demo"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); out = json.loads(r.stdout)
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(out["capacity_orders"]["days_to_capacity"], 270.0)
        with tempfile.TemporaryDirectory() as d:
            store = str(Path(d) / "s.json")
            r = subprocess.run([sys.executable, "-m", "dbadmin", "add", "schema", "--store", store,
                                "--name", "orders", "--engine", "postgres"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            r = subprocess.run([sys.executable, "-m", "dbadmin", "list", "--store", store], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(json.loads(r.stdout)["schemas"][0]["name"], "orders")
    def test_langchain_tools_plain(self):
        from dbadmin.langchain_tools import TOOLS, slow_queries
        self.assertEqual(len(TOOLS), 3)
        fn = slow_queries.fn if hasattr(slow_queries, "fn") else slow_queries
        self.assertEqual(json.loads(fn(str(ROOT / "examples/synthetic_query_log.csv")))["total_ms_all"], 126000.0)

if __name__ == "__main__": unittest.main()
