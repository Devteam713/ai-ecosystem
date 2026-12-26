import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


from deskexit.core import InputError, evaluate_exit, scale_out_plan

BASE = {"symbol": "SYNTH", "side": "long", "entry_price": 1.0,
        "current_price": 1.1, "peak_price": 1.15, "qty": 100,
        "held_hours": 10}


def mod(**kw):
    d = dict(BASE); d.update(kw); return d


class TestExit(unittest.TestCase):
    def test_hold_paper(self):
        r = evaluate_exit(BASE)
        self.assertEqual(r["verdict"], "HOLD_PAPER")
        self.assertTrue(r["paper_only"]); self.assertFalse(r["signed"])
        self.assertFalse(r["sent"]); self.assertAlmostEqual(r["pnl_pct"], 10)

    def test_take_profit(self):
        r = evaluate_exit(mod(current_price=1.45, peak_price=1.6))
        self.assertEqual(r["verdict"], "EXIT_TAKE_PROFIT")
        self.assertEqual(r["trigger_prices"]["take_profit_+40pct"], 1.4)

    def test_stop_loss(self):
        r = evaluate_exit(mod(current_price=0.79, peak_price=1.05))
        self.assertEqual(r["verdict"], "EXIT_STOP_LOSS")

    def test_trailing_from_peak(self):
        r = evaluate_exit(mod(current_price=1.30, peak_price=2.0))
        self.assertEqual(r["verdict"], "EXIT_TRAILING_STOP")
        self.assertAlmostEqual(r["drawdown_from_peak_pct"], 35.0)

    def test_max_hold_and_precedence(self):
        self.assertEqual(evaluate_exit(mod(held_hours=72))["verdict"],
                         "EXIT_MAX_HOLD")
        r = evaluate_exit(mod(held_hours=80, current_price=0.7,
                              peak_price=1.0))
        self.assertEqual(r["verdict"], "EXIT_STOP_LOSS")
        self.assertIn("EXIT_MAX_HOLD", r["triggered_rules"])

    def test_missing_fails_closed(self):
        for drop in ("entry_price", "current_price", "qty", "held_hours"):
            d = {k: v for k, v in BASE.items() if k != drop}
            self.assertEqual(evaluate_exit(d)["verdict"],
                             "UNAVAILABLE_FAIL_CLOSED", drop)

    def test_missing_peak_not_clean_hold(self):
        d = {k: v for k, v in BASE.items() if k != "peak_price"}
        r = evaluate_exit(d)
        self.assertEqual(r["verdict"], "INCOMPLETE_FAIL_CLOSED")
        self.assertTrue(r["unavailable_checks"])

    def test_short_side(self):
        r = evaluate_exit({"side": "short", "entry_price": 10,
                           "current_price": 5.5, "peak_price": 5.0,
                           "qty": 2, "held_hours": 5})
        self.assertEqual(r["verdict"], "EXIT_TAKE_PROFIT")
        self.assertAlmostEqual(r["pnl_usd"], 9.0)

    def test_scale_out_plan_sums_to_position(self):
        plan = scale_out_plan(1.0, 100)
        self.assertEqual(sum(t["fraction_of_position"]
                             for t in plan["tranches"]), 1.0)
        self.assertEqual(plan["tranches"][0]["trigger_price"], 1.4)
        self.assertEqual(plan["hard_stop_price"], 0.8)

    def test_bad_peak_and_secret_refused(self):
        with self.assertRaises(InputError):
            evaluate_exit(mod(current_price=1.2, peak_price=1.1))
        with self.assertRaises(InputError) as cm:
            evaluate_exit(mod(symbol="ghp_" + "y" * 20))
        self.assertNotIn("ghp_", str(cm.exception))


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "deskexit", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_demo_synthetic_paper_flags(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["demo"])
        self.assertEqual(out["data_label"], "synthetic_sample")
        self.assertTrue(out["paper_only"])
        self.assertFalse(out["signed"]); self.assertFalse(out["sent"])

    def test_bad_command_exit2_no_traceback(self):
        r = self.run_cli("no-such-command")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        json.loads(r.stdout)

    def test_secret_arg_refused_no_echo(self):
        secret = "sk_live_" + "z" * 24
        r = self.run_cli("demo", secret)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
