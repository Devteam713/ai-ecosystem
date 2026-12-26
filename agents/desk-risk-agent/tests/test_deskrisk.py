import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


from deskrisk.core import InputError, evaluate_risk, limits

BASE = {"bankroll": 10000, "symbol": "SYNTH", "sector": "memes",
        "proposed_notional": 400, "stop_loss_pct": 20,
        "daily_pnl_pct": -0.5, "correlation_to_portfolio": 0.2,
        "existing_positions": [{"symbol": "OTHER", "sector": "memes",
                                "notional": 300}]}


def mod(**kw):
    d = dict(BASE); d.update(kw); return d


class TestRisk(unittest.TestCase):
    def test_approve_paper_within_caps(self):
        r = evaluate_risk(BASE)
        self.assertEqual(r["verdict"], "APPROVE_PAPER")
        self.assertTrue(r["paper_only"]); self.assertFalse(r["signed"])
        self.assertFalse(r["sent"]); self.assertFalse(r["override_allowed"])
        self.assertEqual(r["risk_usd"], 80.0)

    def test_per_trade_risk_cap_veto(self):
        r = evaluate_risk(mod(proposed_notional=500, stop_loss_pct=30))
        self.assertEqual(r["verdict"], "VETO")
        self.assertTrue(any("per_trade_risk" in x for x in r["veto_reasons"]))

    def test_single_and_total_caps_veto(self):
        r = evaluate_risk(mod(proposed_notional=600, stop_loss_pct=10))
        self.assertEqual(r["verdict"], "VETO")
        big = [{"symbol": "A", "sector": "x", "notional": 500},
                {"symbol": "B", "sector": "y", "notional": 500},
                {"symbol": "SYNTH", "sector": "memes", "notional": 400}]
        r = evaluate_risk(mod(existing_positions=big, proposed_notional=200,
                              stop_loss_pct=10))
        self.assertEqual(r["verdict"], "VETO")

    def test_daily_loss_lockout(self):
        r = evaluate_risk(mod(daily_pnl_pct=-2.0))
        self.assertEqual(r["verdict"], "VETO")
        self.assertTrue(any("lockout" in x for x in r["veto_reasons"]))

    def test_max_three_positions(self):
        three = [{"symbol": s, "sector": "s" + s, "notional": 100}
                 for s in "ABC"]
        self.assertEqual(evaluate_risk(mod(existing_positions=three))
                         ["verdict"], "VETO")
        add = evaluate_risk(mod(existing_positions=three, symbol="A",
                                sector="sA", proposed_notional=100))
        self.assertNotIn("max_positions",
                         [c["check"] for c in add["checks"]
                          if c["status"] == "fail"])

    def test_correlation_veto_and_warning(self):
        self.assertEqual(evaluate_risk(mod(correlation_to_portfolio=0.7))
                         ["verdict"], "VETO")
        r = evaluate_risk(mod(correlation_to_portfolio=0.6))
        self.assertEqual(r["verdict"], "APPROVE_PAPER")
        self.assertTrue(r["warnings"])

    def test_sector_concentration_veto(self):
        ex = [{"symbol": "OTHER", "sector": "memes", "notional": 700}]
        r = evaluate_risk(mod(existing_positions=ex, proposed_notional=400,
                              stop_loss_pct=10))
        self.assertEqual(r["verdict"], "VETO")

    def test_missing_fails_closed(self):
        for drop in ("bankroll", "stop_loss_pct", "daily_pnl_pct",
                     "existing_positions", "correlation_to_portfolio",
                     "sector"):
            d = {k: v for k, v in BASE.items() if k != drop}
            self.assertEqual(evaluate_risk(d)["verdict"], "VETO", drop)

    def test_max_notional_and_limits(self):
        r = evaluate_risk(BASE)
        self.assertEqual(r["max_notional_fitting_caps_usd"], 500.0)
        self.assertEqual(limits()["caps"]["max_open_positions"], 3)

    def test_secret_refused_no_echo(self):
        with self.assertRaises(InputError) as cm:
            evaluate_risk(mod(symbol="sk_live_" + "x" * 20))
        self.assertNotIn("sk_live", str(cm.exception))


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "deskrisk", *args],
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
