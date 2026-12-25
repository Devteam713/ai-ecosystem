import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from strategydesigner.core import InputError, catalog, design, grid, weekly_plan

class TestDesigner(unittest.TestCase):
    def test_catalog_five(self):
        self.assertEqual(len(catalog()), 5)
        for name in ("ma_cross", "rsi_reversion", "breakout", "vwap_trend", "momentum"):
            self.assertIn(name, catalog())
    def test_design_defaults_and_hypothesis(self):
        d = design("ma_cross")
        self.assertTrue(d["hypothesis"]); self.assertTrue(d["paper_only"])
        self.assertIn("75%", d["success_bar"])
    def test_design_rejects(self):
        with self.assertRaises(InputError): design("nope")
        with self.assertRaises(InputError): design("ma_cross", {"fast": 99, "slow": 10})
        with self.assertRaises(InputError): design("ma_cross", {"bogus": 1})
    def test_grid_bounded_and_valid(self):
        g = grid("ma_cross")
        self.assertLessEqual(g["combinations"], 60)
        self.assertTrue(all(c["fast"] < c["slow"] for c in g["grid"]))
    def test_grid_cap_guard(self):
        with self.assertRaises(InputError): grid("momentum", max_combinations=2)
    def test_weekly_plan_personal(self):
        p = weekly_plan()
        self.assertIn("Erik", p["for"]); self.assertTrue(p["paper_only"])
        self.assertFalse(p["orders_placed"])
    def test_secret_refused(self):
        with self.assertRaises(InputError):
            design("ma_cross", note="api_key=sk-1234567890abcdefghij")
    def test_cli_demo(self):
        root = Path(__file__).resolve().parent.parent
        p = subprocess.run([sys.executable, "-m", "strategydesigner", "demo"],
                           cwd=root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["synthetic_sample"])

if __name__ == "__main__":
    unittest.main()
