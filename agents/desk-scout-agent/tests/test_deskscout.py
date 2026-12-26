import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskscout.common import InputError
from deskscout.core import scan

NOW = "2026-12-25T12:00:00Z"
H = 3600_000  # one hour in ms
T0 = 1798200000000  # 2026-12-25T12:00:00Z in ms


def pair(symbol="SYNTH", age_h=3, liq=120000, vol=80000, mcap=600000,
         buys=300, sells=200, price=0.001):
    return {"chainId": "synthetic", "dexId": "synthetic-dex",
            "pairAddress": f"Pair{symbol}",
            "baseToken": {"symbol": symbol, "address": f"Addr{symbol}"},
            "priceUsd": price, "liquidity": {"usd": liq},
            "volume": {"h24": vol}, "marketCap": mcap,
            "pairCreatedAt": T0 - int(age_h * H),
            "txns": {"h24": {"buys": buys, "sells": sells}},
            "priceChange": {"h24": 25.0, "h1": 3.0}}


class TestScout(unittest.TestCase):
    def test_good_pair_candidate_approve(self):
        r = scan({"pairs": [pair()]}, now=NOW)
        self.assertEqual(r["candidate_count"], 1)
        c = r["candidates"][0]
        self.assertEqual(c["verdict"], "approve")
        self.assertGreaterEqual(c["score"], 70)
        self.assertEqual(c["age_hours"], 3.0)

    def test_floors_reject(self):
        r = scan({"pairs": [pair(liq=1000), pair("B", vol=10),
                            pair("C", mcap=1000)]}, now=NOW)
        self.assertEqual(r["candidate_count"], 0)
        self.assertEqual(r["rejected_count"], 3)

    def test_fresh_vs_strict_age(self):
        young = pair(age_h=3)
        self.assertEqual(scan({"pairs": [young]}, now=NOW)["candidate_count"], 1)
        r = scan({"pairs": [young]}, min_age_hours=24, now=NOW)
        self.assertEqual(r["candidate_count"], 0)
        self.assertIn("too young", r["rejected"][0]["reasons"][0])
        self.assertIn("strict", r["mode"])

    def test_under_one_hour_rejected_fresh(self):
        r = scan({"pairs": [pair(age_h=0.5)]}, now=NOW)
        self.assertEqual(r["candidate_count"], 0)

    def test_missing_floor_data_unavailable(self):
        p = pair(); del p["liquidity"]
        r = scan({"pairs": [p]}, now=NOW)
        self.assertEqual(r["candidate_count"], 0)
        self.assertIn("liquidity_usd", r["rejected"][0]["unavailable"])

    def test_future_pair_refused(self):
        r = scan({"pairs": [pair(age_h=-2)]}, now=NOW)
        self.assertEqual(r["candidate_count"], 0)
        self.assertIn("future", r["rejected"][0]["reasons"][0])

    def test_fdv_fallback_labeled(self):
        p = pair(); del p["marketCap"]; p["fdv"] = 700000
        r = scan({"pairs": [p]}, now=NOW)
        self.assertIn("fdv", r["candidates"][0]["market_cap_source"])

    def test_thin_liquidity_dislocation_flag(self):
        r = scan({"pairs": [pair(liq=30000, mcap=2000000, vol=20000)]},
                 now=NOW)
        flags = " ".join(r["candidates"][0]["flags"])
        self.assertIn("dislocation", flags)

    def test_cross_pair_dislocation(self):
        a, b = pair(price=0.001), pair(price=0.0012)
        b["pairAddress"] = "PairOther"
        r = scan({"pairs": [a, b]}, now=NOW)
        self.assertTrue(any("cross-pair" in f for c in r["candidates"]
                            for f in c["flags"]))

    def test_ranking_and_flat_shape(self):
        weak = {"symbol": "WEAK", "address": "AddrWEAK", "price_usd": 1,
                "liquidity_usd": 26000, "volume_h24_usd": 11000,
                "market_cap_usd": 60000,
                "created_at": "2026-12-25T09:00:00Z"}
        r = scan({"pairs": [weak, pair()]}, now=NOW)
        self.assertEqual(r["candidates"][0]["symbol"], "SYNTH")

    def test_bad_input_refused(self):
        with self.assertRaises(InputError):
            scan({"nope": []}, now=NOW)
        with self.assertRaises(InputError):
            scan({"pairs": []}, min_age_hours=-1, now=NOW)


class TestCLI(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "deskscout", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_demo_paper_flags(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["paper_only"])
        self.assertFalse(out["signed"]); self.assertFalse(out["sent"])
        self.assertEqual(out["data_source"], "synthetic_sample")
        self.assertGreaterEqual(out["candidate_count"], 1)
        self.assertGreaterEqual(out["rejected_count"], 1)

    def test_strict_flag(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            json.dump({"pairs": [pair(age_h=3)]}, f); path = f.name
        r = self.run_cli("scan", path, "--strict", "--now", NOW)
        self.assertEqual(json.loads(r.stdout)["candidate_count"], 0)

    def test_malformed_and_secret(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            f.write("{bad"); path = f.name
        r = self.run_cli("scan", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)
        secret = "ghp_" + "y" * 30
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            json.dump({"pairs": [{"symbol": secret}]}, f); path = f.name
        r = self.run_cli("scan", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
