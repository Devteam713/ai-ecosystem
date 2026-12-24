import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ecommerce.core import (catalog_summary, margin_calc, price_for_target_margin,
                            inventory_alerts, order_analytics, listing_quality)
from ecommerce.cli import demo, main
from ecommerce.langchain_tools import TOOLS, SYSTEM_PROMPT

PRODUCTS = [{"sku": "A", "price": 60, "cost": 24, "stock": 40, "reorder_point": 10},
            {"sku": "B", "price": 30, "cost": 11, "stock": 3, "reorder_point": 10},
            {"sku": "C", "price": 18, "cost": 6, "stock": 0, "reorder_point": 5}]

class TestEcommerce(unittest.TestCase):
    def test_catalog_margin_and_value(self):
        c = catalog_summary(PRODUCTS)
        self.assertEqual(c["products"][0]["margin_pct"], 60.0)
        self.assertEqual(c["inventory_value_at_cost"], 993.0)
    def test_catalog_duplicate_and_missing(self):
        c = catalog_summary([{"sku": "A", "price": 1}, {"sku": "A"}, {"price": 2}])
        kinds = [i["issue"] for i in c["issues"]]
        self.assertIn("duplicate_sku", kinds); self.assertIn("missing_sku", kinds)
        self.assertIsNone(c["products"][1]["margin_pct"])
    def test_margin_with_fees(self):
        m = margin_calc(60, 24, fee_pct=3, fee_flat=0.30)
        self.assertEqual(m["fees"], 2.10); self.assertEqual(m["profit_per_unit"], 33.90)
        self.assertEqual(m["markup_pct"], 150.0)
    def test_price_for_target_margin(self):
        r = price_for_target_margin(24, 50, fee_pct=3, fee_flat=0.30)
        self.assertAlmostEqual(r["check"]["margin_pct"], 50.0, delta=0.1)
        with self.assertRaises(ValueError): price_for_target_margin(24, 99, fee_pct=3)
    def test_inventory_alerts(self):
        a = inventory_alerts(PRODUCTS)
        self.assertEqual(a["alert_count"], 2)
        self.assertEqual(a["alerts"][0]["suggested_reorder_qty"], 17)
        self.assertEqual(a["alerts"][1]["alert"], "out_of_stock")
    def test_inventory_unknown_stock(self):
        a = inventory_alerts([{"sku": "X"}])
        self.assertEqual(a["alerts"][0]["alert"], "stock_unknown")
    def test_order_analytics(self):
        csv_text = ("order_id,sku,quantity,amount,status\n"
                    "O1,A,1,60,paid\nO2,B,2,60,paid\nO3,A,1,60,refunded\n")
        r = order_analytics(csv_text)
        self.assertEqual((r["revenue"], r["aov"], r["orders"]), (120.0, 60.0, 2))
        self.assertAlmostEqual(r["refund_rate_pct"], 33.33)
        self.assertEqual(r["top_products"][0]["sku"], "A")
    def test_order_missing_amount_unavailable(self):
        r = order_analytics("order_id,sku\nO1,A\n")
        self.assertFalse(r["available"])
    def test_listing_quality(self):
        full = {k: "x" for k in ("title", "description", "price", "sku",
                "shipping_info", "return_policy", "keywords", "category",
                "dimensions")}
        full["images"] = ["1", "2", "3"]
        self.assertEqual(listing_quality(full)["score_pct"], 100.0)
        weak = listing_quality({"title": "x", "images": ["1"]})
        self.assertIn("images", weak["missing_or_weak"])
    def test_demo_synthetic(self):
        d = demo(); self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["orders"]["revenue"], 325.0)
        self.assertEqual(d["inventory_alerts"]["alert_count"], 2)
    def test_cli_and_tools(self):
        self.assertEqual(main(["margin", "60", "24"]), 0)
        self.assertEqual(len(TOOLS), 3)
        self.assertIn("No store connection", SYSTEM_PROMPT)
        out = subprocess.run([sys.executable, "-m", "ecommerce", "demo"],
            capture_output=True, text=True,
            cwd=Path(__file__).resolve().parent.parent)
        self.assertEqual(out.returncode, 0)
        self.assertTrue(json.loads(out.stdout)["demo"])

if __name__ == "__main__": unittest.main()
