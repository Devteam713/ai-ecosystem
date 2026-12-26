import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from desksniper.common import InputError
from desksniper.core import quote

# spot = 100000 / 100000000 = $0.001
GOOD = {"token": {"symbol": "SYNTH"},
        "pool": {"reserve_quote_usd": 100000, "reserve_token": 100000000},
        "trade_usd": 80, "bankroll_usd": 10000,
        "token_exposure_usd": 0, "desk_exposure_usd": 200,
        "reference_price_usd": 0.00098, "recent_high_usd": 0.0012}


def variant(**kw):
    d = copy.deepcopy(GOOD)
    for k, v in kw.items():
        if v is ...:
            d.pop(k, None)
        else:
            d[k] = v
    return d


class TestSniper(unittest.TestCase):
    def test_good_entry_approves(self):
        r = quote(GOOD)
        self.assertEqual(r["verdict"], "approve")
        self.assertTrue(r["caps"]["within_caps"])
        self.assertAlmostEqual(r["spot_price_usd"], 0.001)
        self.assertLess(r["quote"]["price_impact_pct"], 0.1)

    def test_amm_math(self):
        # trade = 10% of quote reserve -> effective/spot-1 = 10%
        r = quote(variant(trade_usd=10000, bankroll_usd=10000000))
        self.assertAlmostEqual(r["quote"]["price_impact_pct"], 10.0, places=1)
        self.assertEqual(r["verdict"], "reject")  # impact over cap

    def test_position_cap_refuses_with_max(self):
        r = quote(variant(trade_usd=500))  # 1% of 10000 = 100
        self.assertEqual(r["verdict"], "reject")
        self.assertEqual(r["caps"]["max_size_usd"], 100.0)
        self.assertIn("1% position cap", r["refusals"][0])

    def test_token_exposure_cap_binds(self):
        r = quote(variant(token_exposure_usd=480))  # 5% = 500, room 20
        self.assertEqual(r["verdict"], "reject")
        self.assertEqual(r["caps"]["max_size_usd"], 20.0)
        self.assertIn("5% token", r["refusals"][0])

    def test_desk_exposure_cap_binds(self):
        r = quote(variant(desk_exposure_usd=1450))  # 15% = 1500, room 50
        self.assertEqual(r["verdict"], "reject")
        self.assertEqual(r["caps"]["max_size_usd"], 50.0)
        self.assertIn("15% desk", r["refusals"][0])

    def test_no_room_refuses(self):
        r = quote(variant(desk_exposure_usd=2000))
        self.assertEqual(r["verdict"], "reject")
        self.assertEqual(r["caps"]["max_size_usd"], 0.0)

    def test_overextended_refused(self):
        r = quote(variant(reference_price_usd=0.0005))  # spot +100%
        self.assertEqual(r["verdict"], "reject")
        self.assertIn("overextended", r["refusals"][0])

    def test_above_entry_zone_refused(self):
        r = quote(variant(reference_price_usd=0.00085))  # +17.6%, zone +10%
        self.assertEqual(r["verdict"], "reject")
        self.assertIn("entry zone", r["refusals"][0])

    def test_missing_reference_abstains(self):
        r = quote(variant(reference_price_usd=...))
        self.assertEqual(r["verdict"], "abstain")
        self.assertTrue(r["unavailable"])
        self.assertIsNone(r["entry_zone"])

    def test_missing_sizing_fields_refused(self):
        for field in ("bankroll_usd", "token_exposure_usd",
                      "desk_exposure_usd", "trade_usd", "pool"):
            with self.assertRaises(InputError, msg=field):
                quote(variant(**{field: ...}))

    def test_thin_pool_impact_refused(self):
        r = quote(variant(pool={"reserve_quote_usd": 2000,
                                "reserve_token": 2000000}))
        self.assertEqual(r["verdict"], "reject")
        self.assertTrue(any("price impact" in x for x in r["refusals"]))

    def test_min_tokens_out_tolerance(self):
        r = quote(GOOD)
        self.assertLess(r["quote"]["min_tokens_out_at_tolerance"],
                        r["quote"]["tokens_out"])


class TestCLI(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "desksniper", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_demo_paper_flags(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertTrue(out["paper_only"])
        self.assertFalse(out["signed"]); self.assertFalse(out["sent"])
        self.assertEqual(out["data_source"], "synthetic_sample")
        self.assertEqual(out["verdict"], "approve")

    def test_malformed_and_secret(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            f.write("{bad"); path = f.name
        r = self.run_cli("quote", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)
        secret = "password=" + "hunter2hunter2"
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as f:
            json.dump({"token": {"symbol": secret}}, f); path = f.name
        r = self.run_cli("quote", path)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(secret, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
