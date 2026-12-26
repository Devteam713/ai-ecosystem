import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


from desksignal.core import InputError, evaluate_signal

BASE = {"symbol": "SYNTH", "price": 1.2, "momentum_pct": 24,
        "volume_ratio": 2.6, "liquidity_usd": 250000,
        "liquidity_trend_pct": 16, "spread_pct": 0.8,
        "signal_age_minutes": 5}


def mod(**kw):
    d = dict(BASE); d.update(kw); return d


class TestSignal(unittest.TestCase):
    def test_strong_candidate(self):
        r = evaluate_signal(BASE)
        self.assertEqual(r["verdict"], "STRONG_PAPER_CANDIDATE")
        self.assertGreaterEqual(r["score"], 70)
        self.assertTrue(r["requires_risk_veto"])
        self.assertTrue(r["paper_only"]); self.assertFalse(r["sent"])
        self.assertEqual(r["expires_in_minutes"], 25.0)

    def test_overextended_refused(self):
        r = evaluate_signal(mod(momentum_pct=50.01))
        self.assertEqual(r["verdict"], "REFUSED_OVEREXTENDED")
        self.assertIsNone(r["score"])

    def test_exactly_50_scored_not_refused(self):
        r = evaluate_signal(mod(momentum_pct=50.0))
        self.assertNotEqual(r["verdict"], "REFUSED_OVEREXTENDED")
        self.assertIsNotNone(r["score"])

    def test_expired_refused(self):
        r = evaluate_signal(mod(signal_age_minutes=31))
        self.assertEqual(r["verdict"], "REFUSED_EXPIRED")
        r = evaluate_signal(mod(signal_age_minutes=45), ttl_minutes=60)
        self.assertNotEqual(r["verdict"], "REFUSED_EXPIRED")

    def test_missing_fails_closed(self):
        for drop in ("price", "momentum_pct", "volume_ratio",
                     "liquidity_usd", "liquidity_trend_pct",
                     "signal_age_minutes"):
            d = {k: v for k, v in BASE.items() if k != drop}
            self.assertEqual(evaluate_signal(d)["verdict"],
                             "REFUSED_INSUFFICIENT_DATA", drop)

    def test_illiquid_and_wide_spread_refused(self):
        self.assertEqual(evaluate_signal(mod(liquidity_usd=10000))
                         ["verdict"], "REFUSED_ILLIQUID")
        self.assertEqual(evaluate_signal(mod(spread_pct=6.0))
                         ["verdict"], "REFUSED_WIDE_SPREAD")

    def test_weak_candidate_no_signal(self):
        r = evaluate_signal(mod(momentum_pct=-8, volume_ratio=0.6,
                                liquidity_usd=30000,
                                liquidity_trend_pct=-9))
        self.assertEqual(r["verdict"], "NO_SIGNAL")
        self.assertLess(r["score"], 50)

    def test_closes_series_derives_momentum(self):
        d = {k: v for k, v in BASE.items()
             if k not in ("price", "momentum_pct")}
        d["closes"] = [1.0, 1.05, 1.1, 1.18]
        r = evaluate_signal(d)
        self.assertAlmostEqual(r["momentum_pct"], 18.0, places=3)
        d["closes"] = [1.0, 1.6]
        self.assertEqual(evaluate_signal(d)["verdict"],
                         "REFUSED_OVEREXTENDED")

    def test_components_sum_to_score(self):
        r = evaluate_signal(BASE)
        self.assertAlmostEqual(sum(r["components"].values()),
                               r["score"], delta=0.3)

    def test_secret_refused_no_echo(self):
        with self.assertRaises(InputError) as cm:
            evaluate_signal(mod(symbol="AKIA" + "A" * 16))
        self.assertNotIn("AKIA", str(cm.exception))


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "desksignal", *args],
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
