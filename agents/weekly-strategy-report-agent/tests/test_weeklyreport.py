import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from weeklyreport.core import render_markdown, weekly_report
from weeklyreport.engine import synthetic_bars

class TestWeekly(unittest.TestCase):
    def test_synthetic_report_shape(self):
        r = weekly_report(symbols=("BTC",), live=False)
        self.assertTrue(r["paper_only"]); self.assertFalse(r["orders_placed"])
        self.assertEqual(r["strategies_tested"], 5)
        self.assertIn("Erik", r["for"])
        self.assertEqual(r["sources"]["BTC"]["source"], "synthetic_sample")
    def test_ranked_by_expectancy_not_winrate(self):
        r = weekly_report(symbols=("BTC", "ETH"), live=False)
        exps = [x["oos_expectancy_pct"] if x["oos_expectancy_pct"] is not None else -1e9
                for x in r["ranked"]]
        self.assertEqual(exps, sorted(exps, reverse=True))
    def test_supplied_bars(self):
        r = weekly_report(symbols=("BTC",), bars_by_symbol={"BTC": synthetic_bars(500)})
        self.assertEqual(r["sources"]["BTC"]["source"], "supplied")
    def test_verdict_honest(self):
        r = weekly_report(symbols=("BTC",), live=False)
        if not r["best_clears_75_bar"]:
            self.assertIn("No strategy clears", r["verdict"])
        self.assertIn("not profit", r["honest_note"])
    def test_markdown(self):
        md = render_markdown(weekly_report(symbols=("BTC",), live=False))
        self.assertIn("for Erik", md); self.assertIn("Paper-only", md)
        self.assertNotIn("tournament", md.lower())
        self.assertNotIn("champion", md.lower())
    def test_cli_demo(self):
        root = Path(__file__).resolve().parent.parent
        p = subprocess.run([sys.executable, "-m", "weeklyreport", "demo"],
                           cwd=root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["paper_only"])

if __name__ == "__main__":
    unittest.main()
