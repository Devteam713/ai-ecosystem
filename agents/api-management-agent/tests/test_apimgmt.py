import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from apimgmt.core import (ApiError, add_endpoint, add_key_ref,
                          deprecation_report, empty_store, load_store,
                          load_usage_log, rate_limit_plan, rotation_report,
                          usage_analytics)
from apimgmt.secrets_guard import SecretRefused
STORE = ROOT / "examples/synthetic_store.json"

class ApiMgmt(unittest.TestCase):
    def setUp(self): self.store = load_store(STORE)
    def test_deprecation_past_sunset(self):
        d = deprecation_report(self.store, today="2026-12-24")
        self.assertEqual(d["past_sunset"], ["EP-2"])  # sunset 2026-12-01, still deprecated
        self.assertEqual(d["versions_in_use"], ["v1", "v2"]); self.assertFalse(d["executed"])
    def test_endpoint_validation_duplicates(self):
        st = empty_store(); add_endpoint(st, "get", "/v1/x", "v1")
        with self.assertRaises(ApiError): add_endpoint(st, "GET", "/v1/x", "v1")
        with self.assertRaises(ApiError): add_endpoint(st, "FETCH", "/v1/y", "v1")
        with self.assertRaises(ApiError): add_endpoint(st, "GET", "/v1/y", "v1", status="gone")
    def test_rate_limit_plan_math(self):
        plan = rate_limit_plan(1000, 50)  # usable 800, per client 16
        self.assertEqual(plan["usable_rps"], 800.0); self.assertEqual(plan["per_client_rps"], 16.0)
        self.assertEqual(plan["per_client_burst_tokens"], 32)
        self.assertEqual(plan["per_client_daily_quota_at_limit"], 1382400)
        self.assertFalse(plan["executed"])
        with self.assertRaises(ApiError): rate_limit_plan(0, 5)
    def test_key_rotation_overdue(self):
        r = rotation_report(self.store, today="2026-12-24")
        self.assertEqual(r["overdue"], ["KEY-1"])  # 2026-09-01 + 90d = 2026-11-30
        by = {k["id"]: k for k in r["keys"]}
        self.assertEqual(by["KEY-1"]["rotation_due"], "2026-11-30")
        self.assertEqual(by["KEY-2"]["status"], "scheduled")
    def test_key_value_refused_un_echoed(self):
        st = empty_store(); secret = "sk-" + "a1B2" * 6
        with self.assertRaises(SecretRefused) as ctx:
            add_key_ref(st, secret, "owner", "2026-12-01")
        self.assertNotIn(secret, str(ctx.exception)); self.assertEqual(st["keys"], [])
        ok = add_key_ref(st, "vault:api/orders-prod", "owner", "2026-12-01")
        self.assertEqual(ok["key_ref"], "vault:api/orders-prod")
    def test_usage_analytics(self):
        u = usage_analytics(load_usage_log(ROOT / "examples/synthetic_usage_log.csv"))
        self.assertEqual(u["total_requests"], 1270); self.assertEqual(u["errors_4xx_5xx"], 20)
        self.assertEqual(u["error_rate_pct"], 1.57); self.assertEqual(u["avg_latency_ms"], 95.7)
        self.assertEqual(u["top_endpoints"][0]["endpoint"], "GET /v2/orders")
    def test_usage_log_validation_and_secret(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "u.csv"; p.write_text("endpoint,status\nGET /x,200\n")
            with self.assertRaises(ApiError): load_usage_log(p)
            secret = "AKIA" + "C" * 16
            p.write_text(f"endpoint,status,latency_ms\n{secret},200,5\n")
            with self.assertRaises(SecretRefused) as ctx: load_usage_log(p)
            self.assertNotIn(secret, str(ctx.exception))
    def test_cli_demo_and_secret_exit(self):
        r = subprocess.run([sys.executable, "-m", "apimgmt", "demo"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); out = json.loads(r.stdout)
        self.assertIn("SYNTHETIC", out["data_label"]); self.assertEqual(out["usage"]["total_requests"], 1270)
        secret = "sk-" + "z9Y8" * 6
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, "-m", "apimgmt", "add", "key", "--store", str(Path(d) / "s.json"),
                                "--key-ref", secret, "--owner", "o", "--created-on", "2026-12-01"],
                               cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 2); self.assertNotIn(secret, r.stderr + r.stdout)
    def test_cli_ratelimit(self):
        r = subprocess.run([sys.executable, "-m", "apimgmt", "ratelimit", "--total-rps", "1000",
                            "--clients", "50"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout)["per_client_rps"], 16.0)
    def test_langchain_tools_plain(self):
        from apimgmt.langchain_tools import TOOLS, plan_rate_limit
        self.assertEqual(len(TOOLS), 4)
        fn = plan_rate_limit.fn if hasattr(plan_rate_limit, "fn") else plan_rate_limit
        self.assertEqual(json.loads(fn(1000, 50))["per_client_rps"], 16.0)

if __name__ == "__main__": unittest.main()
