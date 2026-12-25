import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from riskvalidator.core import (InputError, gate_75, monte_carlo,
                                overfit_check, parse_returns, stats)

class TestValidator(unittest.TestCase):
    def test_75pct_can_still_lose(self):
        r = [0.001]*75 + [-0.01]*25
        s = stats(r)
        self.assertEqual(s["win_rate_pct"], 75.0)
        self.assertLess(s["expectancy_pct_per_trade"], 0)
        self.assertFalse(gate_75(r, r)["passed"])
    def test_gate_passes_genuine(self):
        r = [0.02]*80 + [-0.01]*20
        g = gate_75(r, r)
        self.assertTrue(g["passed"], g["checks"])
    def test_gate_needs_oos(self):
        r = [0.02]*80 + [-0.01]*20
        self.assertFalse(gate_75(r)["passed"])
    def test_gate_needs_sample(self):
        r = [0.02]*8 + [-0.01]*2
        self.assertFalse(gate_75(r, r)["passed"])
    def test_breakeven_winrate(self):
        s = stats([0.03]*50 + [-0.01]*50)
        self.assertAlmostEqual(s["breakeven_win_rate_pct"], 25.0, places=1)
    def test_wilson_ci_shrinks(self):
        small = stats([0.01]*8 + [-0.01]*2)["win_rate_95ci_pct"]
        big = stats([0.01]*800 + [-0.01]*200)["win_rate_95ci_pct"]
        self.assertLess(big[1]-big[0], small[1]-small[0])
    def test_monte_carlo(self):
        mc = monte_carlo([0.02]*60 + [-0.01]*40, runs=200)
        self.assertIn("prob_losing_run_pct", mc)
        self.assertLessEqual(mc["final_return_pct_p5"], mc["final_return_pct_median"])
    def test_overfit_warnings(self):
        o = overfit_check([0.02]*50, [-0.01]*30, combinations_tried=40)
        self.assertEqual(o["overfit_risk"], "high"); self.assertTrue(o["warnings"])
    def test_parse_and_reject(self):
        self.assertEqual(parse_returns('{"trade_returns":[0.01,-0.02]}'), [0.01, -0.02])
        with self.assertRaises(InputError): parse_returns("")
        with self.assertRaises(InputError): stats([])
        with self.assertRaises(InputError): stats([-1.5])
        with self.assertRaises(InputError): parse_returns("secret=abcdefgh12345678")
    def test_cli_demo(self):
        root = Path(__file__).resolve().parent.parent
        p = subprocess.run([sys.executable, "-m", "riskvalidator", "demo"],
                           cwd=root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertTrue(out["synthetic_sample"])
        self.assertFalse(out["gate"]["passed"])

if __name__ == "__main__":
    unittest.main()
