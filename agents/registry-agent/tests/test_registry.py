import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from registry.cli import main
from registry.core import (RegistryStore, SecretRefusedError, entities_of,
    expiry_alerts, export_csv, export_json, find_duplicates, fleet_sync,
    import_csv, import_json, load_json, registry_summary, search_entities,
    validate_entity)
ROOT = Path(__file__).resolve().parent.parent
DATA = load_json(ROOT / "examples" / "synthetic_registry.json")
ENTS = entities_of(DATA)
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(args)
    return code, buf.getvalue()

class TestValidationAndSecrets(unittest.TestCase):
    def test_normalize_and_aliases(self):
        e = validate_entity({"type": "Domain", "name": "Example.org",
                             "expires_date": "2027-01-01", "tags": "web, prod"})
        self.assertEqual(e["id"], "domain-example-org")
        self.assertEqual(e["type"], "domain")
        self.assertEqual(e["expires"], "2027-01-01")
        self.assertEqual(e["tags"], ["prod", "web"])
        self.assertEqual(e["status"], "active")
    def test_missing_type_or_name_and_bad_date(self):
        with self.assertRaises(ValueError):
            validate_entity({"name": "x"})
        with self.assertRaises(ValueError):
            validate_entity({"type": "domain", "name": "x",
                             "expires": "next year"})
    def test_secret_field_refused(self):
        with self.assertRaises(SecretRefusedError):
            validate_entity({"type": "account", "name": "x",
                             "password": "hunter2-example"})
        with self.assertRaises(SecretRefusedError):
            validate_entity({"type": "key", "name": "x",
                             "api_key": "whatever"})
    def test_secret_values_refused_reference_allowed(self):
        fake_key = "sk-" + "x" * 32
        with self.assertRaises(SecretRefusedError):
            validate_entity({"type": "key", "name": "x",
                             "reference": fake_key})
        with self.assertRaises(SecretRefusedError):
            validate_entity({"type": "key", "name": "x",
                             "notes": "token is " + "a1" * 30})
        ok = validate_entity({"type": "key", "name": "x",
                              "reference": "vault://synthetic/api-key"})
        self.assertEqual(ok["reference"], "vault://synthetic/api-key")

class TestQueries(unittest.TestCase):
    def test_summary_counts(self):
        s = registry_summary(ENTS)
        self.assertEqual(s["entity_count"], 11)
        self.assertEqual(s["by_type"]["agent"], 3)
        self.assertEqual(s["by_type"]["domain"], 2)
        self.assertEqual(s["by_status"], {"active": 10, "retired": 1})
    def test_search_filters(self):
        self.assertEqual(search_entities(ENTS, tag="fleet")["match_count"], 3)
        self.assertEqual(search_entities(ENTS, type="domain")["match_count"], 2)
        self.assertEqual(search_entities(ENTS, status="retired")["match_count"], 1)
        self.assertEqual(search_entities(ENTS, owner="example-team",
                                         text="vault")["match_count"], 3)
        self.assertEqual(search_entities(ENTS, text="no-such-thing")
                         ["match_count"], 0)
    def test_expiry_alerts(self):
        r = expiry_alerts(ENTS, as_of="2026-01-01", within_days=90)
        self.assertEqual(r["alert_count"], 5)
        self.assertEqual(r["overdue_count"], 1)
        self.assertEqual(r["alerts"][0]["id"], "domain-example-dupe")
        self.assertEqual(r["alerts"][0]["days_until"], -17)
        self.assertTrue(r["alerts"][0]["overdue"])
        self.assertEqual(r["missing_expiry_count"], 6)
        narrow = expiry_alerts(ENTS, as_of="2026-01-01", within_days=10)
        self.assertEqual([a["id"] for a in narrow["alerts"]],
                         ["domain-example-dupe", "key-synthetic-api"])
    def test_duplicates(self):
        d = find_duplicates(ENTS)
        self.assertTrue(d["has_duplicates"])
        self.assertEqual(d["duplicate_name_groups"][0]["normalized_name"],
                         "example com")
        self.assertEqual(d["duplicate_reference_groups"][0]["reference"],
                         "registrar:example")
        self.assertEqual(d["duplicate_ids"], [])

class TestStoreAndIo(unittest.TestCase):
    def test_store_add_update_audit(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "store.json"
            store = RegistryStore(path)
            store.add({"id": "d1", "type": "domain", "name": "a.example"},
                      at="2026-01-01T00:00:00+00:00", actor="test")
            out = store.update("d1", {"status": "retired"},
                               at="2026-01-02T00:00:00+00:00")
            self.assertEqual(out["changed_fields"], ["status"])
            reloaded = RegistryStore(path)
            self.assertEqual(reloaded.entities[0]["status"], "retired")
            self.assertEqual([a["action"] for a in reloaded.audit],
                             ["add", "update"])
            self.assertEqual(reloaded.audit[1]["changed_fields"], ["status"])
            with self.assertRaises(ValueError):
                reloaded.add({"id": "d1", "type": "domain", "name": "b"})
            with self.assertRaises(ValueError):
                reloaded.update("nope", {"status": "x"})
            with self.assertRaises(SecretRefusedError):
                reloaded.update("d1", {"notes": "sk-" + "y" * 32})
    def test_json_and_csv_round_trip(self):
        self.assertEqual(import_json(export_json(ENTS)), ENTS)
        tricky = [dict(ENTS[3], notes="comma, quote \"x\" and; semicolon")]
        back = import_csv(export_csv(tricky))
        self.assertEqual(back[0]["notes"], tricky[0]["notes"])
        self.assertEqual(back[0]["tags"], tricky[0]["tags"])
        self.assertEqual(import_csv(export_csv(ENTS)), ENTS)
    def test_fleet_sync_temp_workspace(self):
        with tempfile.TemporaryDirectory() as td:
            for name in ("alpha-agent", "beta-agent", "not-an-agent-dir",
                         "plain"):
                (Path(td) / name).mkdir()
            ents = [{"id": "a1", "type": "agent", "name": "alpha-agent"},
                    {"id": "g1", "type": "agent", "name": "ghost-agent"},
                    {"id": "d1", "type": "domain", "name": "x.example"}]
            r = fleet_sync(td, ents)
            self.assertEqual(r["on_disk_count"], 2)
            self.assertEqual(r["registered"], ["alpha-agent"])
            self.assertEqual(r["unregistered_on_disk"], ["beta-agent"])
            self.assertEqual(r["missing_on_disk"], ["g1"])
            self.assertTrue(r["drift"])

class TestCliAndTools(unittest.TestCase):
    def test_cli_demo_synthetic_numbers(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["registry"]["entity_count"], 11)
        exp = d["expiry_as_of_2026-01-01_within_90d"]
        self.assertEqual((exp["alert_count"], exp["overdue_count"],
                          exp["missing_expiry_count"]), (5, 1, 6))
        self.assertIn("REAL", d["fleet_sync"]["counts_label"])
        self.assertIsInstance(d["fleet_sync"]["on_disk_count"], int)
    def test_cli_search_and_secret_exit_2(self):
        code, out = run_cli(["search",
                             str(ROOT / "examples" / "synthetic_registry.json"),
                             "--type", "domain"])
        self.assertEqual(json.loads(out)["match_count"], 2)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text(json.dumps({"entities": [
                {"type": "key", "name": "x", "password": "nope-example"}]}))
            err = io.StringIO()
            with redirect_stderr(err):
                code = main(["list", str(bad)])
            self.assertEqual(code, 2)
            self.assertIn("secret value refused", err.getvalue())
    def test_langchain_tools_plain(self):
        from registry import langchain_tools as lt
        fn = lt.registry_expiry
        path = str(ROOT / "examples" / "synthetic_registry.json")
        out = fn.invoke({"path": path}) if hasattr(fn, "invoke") else fn(path)
        self.assertIn("missing_expiry", json.loads(out))
        self.assertIn("NEVER STORED", lt.SYSTEM_PROMPT)
        self.assertIn("approval", lt.SYSTEM_PROMPT)
if __name__ == "__main__":
    unittest.main()
