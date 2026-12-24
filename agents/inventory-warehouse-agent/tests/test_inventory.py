import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from inventory.cli import main
from inventory.core import (abc_classification, adjustment_plan,
    cycle_counts, load_json, reorder_alerts, shrinkage, stock_levels,
    validate_movements)
ROOT = Path(__file__).resolve().parent.parent
DATA = load_json(ROOT / "examples" / "synthetic_inventory.json")
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(args)
    return code, buf.getvalue()

class TestStock(unittest.TestCase):
    def test_stock_after_movements(self):
        s = stock_levels(DATA)
        self.assertEqual((s["sku_count"], s["location_count"]), (5, 6))
        self.assertEqual(s["total_units"], 720.0)
        by = {x["sku"]: x for x in s["skus"]}
        self.assertEqual(by["SKU-100"]["qty_total"], 70.0)   # 100-30, xfer net 0
        self.assertEqual(by["SKU-300"]["qty_total"], 595.0)  # 500+100-5
        locs = {(l["sku"], l["bin"]): l["qty"] for l in s["locations"]}
        self.assertEqual(locs[("SKU-100", "A1")], 60.0)
        self.assertEqual(locs[("SKU-100", "A9")], 10.0)
        self.assertEqual(s["stock_value"]["total_of_available"], 2445.0)
        self.assertFalse(s["stock_value"]["complete"])  # SKU-400 no cost
    def test_missing_cost_unavailable(self):
        by = {x["sku"]: x for x in stock_levels(DATA)["skus"]}
        self.assertFalse(by["SKU-400"]["stock_value"]["available"])
    def test_negative_stock_flagged_not_clamped(self):
        data = {"items": [{"sku": "X", "bin": "A1", "qty_on_hand": 5}],
                "movements": [{"sku": "X", "type": "issue", "qty": 8,
                               "bin": "A1"}]}
        s = stock_levels(data)
        self.assertEqual(s["skus"][0]["qty_total"], -3.0)
        self.assertEqual(len(s["negative_locations"]), 1)
    def test_movement_validation(self):
        with self.assertRaises(ValueError):  # unknown sku
            validate_movements({"items": [{"sku": "X"}],
                "movements": [{"sku": "Y", "type": "receipt", "qty": 1}]})
        with self.assertRaises(ValueError):  # transfer same bin
            validate_movements({"items": [{"sku": "X"}],
                "movements": [{"sku": "X", "type": "transfer", "qty": 1,
                               "from_bin": "A1", "to_bin": "A1"}]})
        with self.assertRaises(ValueError):  # issue qty must be > 0
            validate_movements({"items": [{"sku": "X"}],
                "movements": [{"sku": "X", "type": "issue", "qty": -1}]})

class TestCountsReorderAbcShrinkage(unittest.TestCase):
    def test_cycle_counts(self):
        c = cycle_counts(DATA)
        self.assertEqual(c["count_lines"], 5)
        self.assertEqual(c["exact_matches"], 2)
        self.assertEqual(c["accuracy_pct"], 40.0)
        self.assertEqual(c["total_variance_units"], -5.0)
        var = {(r["sku"], r["bin"]): r["variance_units"] for r in c["rows"]}
        self.assertEqual(var[("SKU-100", "A1")], -2.0)
        self.assertEqual(var[("SKU-500", "C1")], 2.0)
    def test_shrinkage(self):
        s = shrinkage(DATA)
        self.assertEqual(s["count_shortage_units"], -7.0)
        self.assertEqual(s["count_shortage_value"]["total_of_available"], -15.0)
        self.assertEqual(s["count_overage_units"], 2.0)
        self.assertEqual(s["recorded_loss_units"], -5.0)  # damage adjustment
    def test_reorder_alerts_and_unavailable(self):
        r = reorder_alerts(DATA)
        self.assertEqual(r["alert_count"], 1)
        alert = r["alerts"][0]
        self.assertEqual(alert["sku"], "SKU-200")
        self.assertEqual(alert["shortfall_to_point"], 5.0)
        self.assertFalse(alert["suggested_order_qty"]["available"])
        self.assertEqual([u["sku"] for u in r["unavailable"]], ["SKU-400"])
    def test_abc(self):
        a = abc_classification(DATA)
        self.assertEqual(a["by_class"], {"A": 3, "B": 1})
        self.assertEqual(a["total_annual_usage_value_classified"], 16400.0)
        self.assertEqual([u["sku"] for u in a["unclassified"]], ["SKU-400"])
        # C class exists when a long tail is supplied
        data = {"items": [
            {"sku": "BIG", "annual_usage_value": 900},
            {"sku": "MID", "annual_usage_value": 80},
            {"sku": "tiny", "annual_usage_value": 20}]}
        classes = {r["sku"]: r["class"]
                   for r in abc_classification(data)["rows"]}
        self.assertEqual(classes, {"BIG": "A", "MID": "B", "tiny": "C"})
        with self.assertRaises(ValueError):
            abc_classification(DATA, a_pct=95, b_pct=80)

class TestGateCliTools(unittest.TestCase):
    def test_adjustment_plan_gate(self):
        blocked = adjustment_plan(DATA)
        self.assertEqual(blocked["status"], "approval_required")
        self.assertFalse(blocked["applied"])
        ok = adjustment_plan(DATA, approved=True, approved_by="Erik")
        self.assertFalse(ok["applied"])
        self.assertEqual(ok["proposed_count"], 3)  # -2, -5, +2 variances
        self.assertEqual(sorted(p["qty"] for p in ok["proposed_adjustments"]),
                         [-5.0, -2.0, 2.0])
    def test_cli_demo(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["stock"]["total_units"], 720.0)
        self.assertEqual(d["reorder"]["alert_count"], 1)
    def test_cli_bad_input_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text(json.dumps({"items": [{"sku": "X"}],
                "movements": [{"sku": "X", "type": "teleport", "qty": 1}]}))
            err = io.StringIO()
            with redirect_stderr(err):
                code = main(["stock", str(p)])
            self.assertEqual(code, 2)
    def test_langchain_tools_plain(self):
        from inventory import langchain_tools as lt
        fn = lt.inventory_stock
        path = str(ROOT / "examples" / "synthetic_inventory.json")
        out = fn.invoke({"path": path}) if hasattr(fn, "invoke") else fn(path)
        self.assertEqual(json.loads(out)["sku_count"], 5)
        self.assertIn("distinct from", lt.SYSTEM_PROMPT)
if __name__ == "__main__":
    unittest.main()
