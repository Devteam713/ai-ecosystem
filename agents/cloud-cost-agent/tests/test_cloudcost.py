import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from cloudcost.core import (CostError, analyze, budget_alerts, load_billing_csv,
                            month_over_month, unit_cost, waste_flags)
from cloudcost.secrets_guard import SecretRefused
CSV = ROOT / "examples/synthetic_billing.csv"

class CloudCost(unittest.TestCase):
    def setUp(self): self.rows = load_billing_csv(CSV)
    def test_totals_and_grouping(self):
        out = analyze(self.rows)
        self.assertEqual(out["total_cost"], 1785.0); self.assertEqual(out["rows"], 9)
        self.assertEqual(out["by_service"][0], {"name": "compute", "cost": 1300.0})
        self.assertEqual({x["name"]: x["cost"] for x in out["by_tag"]}["untagged"], 315.0)
        self.assertFalse(out["executed"])
    def test_waste_heuristics_labeled(self):
        w = waste_flags(self.rows)
        self.assertEqual(w["flagged_cost_by_type"], {"idle": 240.0, "oversized_candidate": 200.0, "untagged": 315.0})
        self.assertEqual(w["rows_without_utilization"], 2)
        self.assertIn("HEURISTIC", w["label"])
    def test_budget_alerts(self):
        b = budget_alerts(self.rows, {"compute": 500, "total": 1000})
        dec = {(a["scope"], a["month"]): a for a in b["alerts"]}
        self.assertEqual(dec[("compute", "2026-12")]["level"], "over")   # 780/500
        self.assertEqual(dec[("total", "2026-11")]["level"], "ok")       # 750/1000=75%
        self.assertEqual(budget_alerts(self.rows, {})["status"], "unavailable")
    def test_month_over_month(self):
        m = month_over_month(self.rows)
        self.assertEqual(m["variance"][0]["delta"], 285.0)
        self.assertEqual(m["variance"][0]["delta_pct"], 38.0)
        self.assertEqual(m["latest_by_service"]["compute"]["delta"], 260.0)
    def test_mom_single_month_unavailable(self):
        one = [r for r in self.rows if r["month"] == "2026-11"]
        self.assertEqual(month_over_month(one)["status"], "unavailable")
    def test_unit_cost(self):
        self.assertEqual(unit_cost(self.rows, 2500, "order")["cost_per_unit"], 0.714)
        self.assertEqual(unit_cost(self.rows)["status"], "unavailable")
        with self.assertRaises(CostError): unit_cost(self.rows, 0)
    def test_missing_columns_and_bad_cost(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.csv"; p.write_text("date,service,cost\n2026-01-01,compute,5\n")
            with self.assertRaises(CostError): load_billing_csv(p)
            p.write_text("date,service,account,tag,cost\n2026-01-01,compute,a,t,abc\n")
            with self.assertRaises(CostError): load_billing_csv(p)
            with self.assertRaises(CostError): load_billing_csv(Path(d) / "nope.csv")
    def test_secret_in_csv_refused_un_echoed(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.csv"
            secret = "AKIA" + "A" * 16
            p.write_text(f"date,service,account,tag,cost,resource\n2026-01-01,compute,a,t,5,{secret}\n")
            with self.assertRaises(SecretRefused) as ctx: load_billing_csv(p)
            self.assertNotIn(secret, str(ctx.exception))
    def test_cli_demo_and_errors(self):
        r = subprocess.run([sys.executable, "-m", "cloudcost", "demo"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertIn("SYNTHETIC", out["data_label"]); self.assertEqual(out["total_cost"], 1785.0)
        r = subprocess.run([sys.executable, "-m", "cloudcost", "analyze", "missing.csv"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2); self.assertIn("error:", r.stderr)
    def test_langchain_tools_plain(self):
        from cloudcost.langchain_tools import TOOLS, analyze_billing
        self.assertEqual(len(TOOLS), 3)
        fn = analyze_billing.fn if hasattr(analyze_billing, "fn") else analyze_billing
        self.assertEqual(json.loads(fn(str(CSV)))["total_cost"], 1785.0)
    def test_learning_secret_refusal(self):
        import importlib.util
        _spec = importlib.util.spec_from_file_location(
            "cloud_cost_agent_learning", ROOT / "learning.py")
        learning = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(learning)
        with self.assertRaises(ValueError):
            learning.record_feedback("task", "success", notes="password=hunter2example")

if __name__ == "__main__": unittest.main()
