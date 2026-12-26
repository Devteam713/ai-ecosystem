import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskwhale.common import InputError
from deskwhale.core import analyze


def tx(wallet, side, amount, ts=None):
    t = {"wallet": wallet, "side": side, "amount_usd": amount}
    if ts is not None:
        t["timestamp"] = ts
    return t


ACCUM = {"token": {"symbol": "SYNTH"}, "transactions": [
    tx("W1", "buy", 20000), tx("W2", "buy", 15000), tx("W3", "buy", 12000),
    tx("W4", "sell", 3000), tx("W5", "buy", 8000), tx("W6", "sell", 2000)]}


class TestWhale(unittest.TestCase):
    def test_accumulation_approves(self):
        r = analyze(ACCUM)
        self.assertEqual(r["classification"], "accumulation")
        self.assertEqual(r["verdict"], "approve")
        self.assertEqual(r["net_flow_usd"], 50000.0)
        self.assertEqual(r["whale_trades"], 3)

    def test_distribution_rejects(self):
        d = {"transactions": [tx("W1", "sell", 20000), tx("W2", "sell", 15000),
                              tx("W3", "buy", 2000), tx("W4", "sell", 9000)]}
        r = analyze(d)
        self.assertEqual(r["classification"], "distribution")
        self.assertEqual(r["verdict"], "reject")

    def test_mixed_abstains(self):
        d = {"transactions": [tx("W1", "buy", 10000), tx("W2", "sell", 9500),
                              tx("W3", "buy", 5000), tx("W4", "sell", 5200)]}
        r = analyze(d)
        self.assertEqual(r["classification"], "mixed/balanced")
        self.assertEqual(r["verdict"], "abstain")

    def test_concentration_hhi(self):
        d = {"transactions": [tx("BIG", "buy", 90000), tx("S1", "buy", 5000),
                              tx("S2", "buy", 5000)]}
        r = analyze(d)
        self.assertEqual(r["top_wallet"], "BIG")
        self.assertGreater(r["top_wallet_share"], 0.85)
        self.assertGreater(r["concentration_hhi"], 0.8)

    def test_wash_round_trip_high_rejects(self):
        d = {"transactions": [tx("WASH", "buy", 50000), tx("WASH", "sell", 49000),
                              tx("W1", "buy", 4000), tx("W2", "buy", 3000)]}
        r = analyze(d)
        self.assertEqual(r["wash_heuristics"]["risk"], "high")
        self.assertIn("WASH", r["wash_heuristics"]["round_trip_wallets"])
        self.assertEqual(r["verdict"], "reject")
        self.assertIn("not proof", r["wash_heuristics"]["label"])

    def test_equal_amount_pairs_flagged(self):
        d = {"transactions": [tx("A", "buy", 7777), tx("B", "sell", 7777),
                              tx("C", "buy", 7777), tx("D", "sell", 7777),
                              tx("E", "buy", 7777), tx("F", "sell", 7777),
                              tx("G", "buy", 20000)]}
        r = analyze(d)
        self.assertGreaterEqual(
            r["wash_heuristics"]["equal_amount_opposite_pairs"], 3)
        self.assertEqual(r["wash_heuristics"]["risk"], "high")

    def test_rapid_flips_need_timestamps(self):
        d = {"transactions": [
            tx("F", "buy", 5000, "2026-12-25T10:00:00Z"),
            tx("F", "sell", 4800, "2026-12-25T10:20:00Z"),
            tx("F", "buy", 5100, "2026-12-25T10:40:00Z"),
            tx("G", "buy", 20000, "2026-12-25T11:00:00Z")]}
        r = analyze(d)
        self.assertGreaterEqual(r["wash_heuristics"]["rapid_flips_within_1h"], 2)
        r2 = analyze(ACCUM)
        self.assertIsNone(r2["wash_heuristics"]["rapid_flips_within_1h"])
        self.assertTrue(r2["unavailable"])

    def test_invalid_txns_excluded_and_counted(self):
        d = {"transactions": ACCUM["transactions"] + [
            {"wallet": "X", "side": "hold", "amount_usd": 5},
            {"side": "buy", "amount_usd": 5},
            {"wallet": "Y", "side": "buy", "amount_usd": -1}]}
        r = analyze(d)
        self.assertEqual(r["transactions_excluded"], 3)
        self.assertEqual(r["verdict"], "approve")

    def test_no_usable_data_unavailable(self):
        r = analyze({"transactions": []})
        self.assertEqual(r["verdict"], "unavailable")
        self.assertIsNone(r["score"])

    def test_low_sample_abstains(self):
        r = analyze({"transactions": [tx("W1", "buy", 50000)]})
        self.assertEqual(r["verdict"], "abstain")

    def test_bad_shape_refused(self):
        with self.assertRaises(InputError):
            analyze({"nope": 1})


class TestCLI(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "deskwhale", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_demo_paper_flags(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["paper_only"])
        self.assertFalse(out["signed"]); self.assertFalse(out["sent"])
        self.assertEqual(out["data_source"], "synthetic_sample")
        self.assertEqual(out["classification"], "accumulation")

    def test_malformed_and_secret(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            f.write("{bad"); path = f.name
        r = self.run_cli("analyze", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)
        secret = "xoxb-" + "1" * 20
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            json.dump({"transactions": [{"wallet": secret, "side": "buy",
                                         "amount_usd": 1}]}, f)
            path = f.name
        r = self.run_cli("analyze", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
