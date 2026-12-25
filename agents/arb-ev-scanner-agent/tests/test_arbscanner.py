import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arbscanner.odds import (InputError, american_to_decimal, arbitrage,
                             clv, convert, decimal_to_american,
                             deposit_match, expected_value,
                             free_bet_conversion, kelly, middle, no_vig,
                             parse_odds)
from arbscanner.scanner import load_snapshot, scan


class TestConversions(unittest.TestCase):
    def test_american_decimal_roundtrip(self):
        self.assertAlmostEqual(american_to_decimal(150), 2.5)
        self.assertAlmostEqual(american_to_decimal(-200), 1.5)
        self.assertEqual(decimal_to_american(2.5), 150)
        self.assertEqual(decimal_to_american(1.5), -200)

    def test_fractional_and_convert(self):
        self.assertAlmostEqual(parse_odds("5/2"), 3.5)
        c = convert(-110, "american")
        self.assertAlmostEqual(c["decimal"], 1.909091, places=5)
        self.assertAlmostEqual(c["implied_probability"], 0.52381, places=4)

    def test_invalid_odds_refused(self):
        for bad in (0, -50, 50):
            with self.assertRaises(InputError):
                american_to_decimal(bad)
        with self.assertRaises(InputError):
            parse_odds(1.0, "decimal")


class TestNoVig(unittest.TestCase):
    def test_symmetric_market(self):
        r = no_vig([american_to_decimal(-110)] * 2)
        self.assertAlmostEqual(r["fair_probabilities"][0], 0.5)
        self.assertAlmostEqual(r["overround"], 0.047619, places=5)

    def test_fair_probabilities_sum_to_one(self):
        r = no_vig([2.6, 3.4, 2.9])
        self.assertAlmostEqual(sum(r["fair_probabilities"]), 1.0, places=5)


class TestArbitrage(unittest.TestCase):
    def test_two_way_arb(self):
        legs = [{"book": "A", "outcome": "Home", "decimal": 2.05},
                {"book": "B", "outcome": "Away",
                 "decimal": american_to_decimal(-102)}]
        r = arbitrage(legs, 100.0)
        self.assertTrue(r["is_arbitrage"])
        self.assertGreater(r["guaranteed_profit"], 0)
        payouts = [leg["payout_if_wins"] for leg in r["legs"]]
        self.assertAlmostEqual(payouts[0], payouts[1], delta=0.02)
        self.assertAlmostEqual(sum(l["stake"] for l in r["legs"]), 100.0,
                               delta=0.02)

    def test_no_arb_reported_honestly(self):
        legs = [{"book": "A", "outcome": "Home",
                 "decimal": american_to_decimal(-110)},
                {"book": "B", "outcome": "Away",
                 "decimal": american_to_decimal(-110)}]
        r = arbitrage(legs, 100.0)
        self.assertFalse(r["is_arbitrage"])
        self.assertIsNone(r["guaranteed_profit"])
        self.assertLess(r["roi_percent"], 0)

    def test_three_way_arb(self):
        legs = [{"book": b, "outcome": o, "decimal": d} for b, o, d in
                [("A", "Home", 2.7), ("B", "Draw", 3.6), ("C", "Away", 3.0)]]
        self.assertTrue(arbitrage(legs, 300.0)["is_arbitrage"])

    def test_rounding_residual_shown(self):
        legs = [{"book": "A", "outcome": "Home", "decimal": 2.05},
                {"book": "B", "outcome": "Away",
                 "decimal": american_to_decimal(-102)}]
        r = arbitrage(legs, 100.0, round_to=5.0)
        self.assertIn("worst_case_profit", r["rounded"])
        self.assertLessEqual(r["rounded"]["worst_case_profit"],
                             r["rounded"]["best_case_profit"])


class TestEvKellyClv(unittest.TestCase):
    def test_positive_ev(self):
        r = expected_value(2.1, 0.5, stake=100.0)
        self.assertTrue(r["is_positive_ev"])
        self.assertAlmostEqual(r["ev_on_stake"], 5.0)

    def test_kelly_capped_and_fractional(self):
        r = kelly(2.1, 0.55, bankroll=1000.0, fraction=0.25,
                  cap_percent=2.0)
        self.assertGreater(r["full_kelly_fraction"], 0)
        self.assertLessEqual(r["recommended_stake"], 20.0)

    def test_kelly_no_stake_when_negative_ev(self):
        r = kelly(1.91, 0.5, bankroll=1000.0)
        self.assertEqual(r["recommended_stake"], 0.0)

    def test_clv(self):
        r = clv(2.1, american_to_decimal(-110),
                american_to_decimal(-110))
        self.assertTrue(r["beat_the_close"])
        self.assertAlmostEqual(r["fair_closing_decimal"], 2.0)


class TestMiddlePromo(unittest.TestCase):
    def test_middle_ev_and_breakeven(self):
        a = {"book": "A", "line": -3.5, "decimal": american_to_decimal(-110)}
        b = {"book": "B", "line": 4.5, "decimal": american_to_decimal(-110)}
        r = middle(a, b, hit_probability=0.10, total_stake=100.0)
        self.assertEqual(r["middle_gap_points"], 8.0)
        self.assertGreater(r["profit_if_middle_hits"], 80)
        self.assertLess(r["profit_if_one_leg_wins"], 0)
        self.assertGreater(r["expected_value"], 0)

    def test_free_bet_conversion(self):
        r = free_bet_conversion(100.0, 3.0, 1.5)
        # winnings 200, hedge 133.33, locked 66.67 = 66.67% conversion
        self.assertAlmostEqual(r["locked_profit"], 66.67, delta=0.01)
        self.assertAlmostEqual(r["conversion_percent"], 66.67, delta=0.01)

    def test_deposit_match(self):
        r = deposit_match(500.0, 100.0, 500.0, rollover_multiple=1.0)
        self.assertEqual(r["bonus"], 500.0)
        self.assertEqual(r["wagering_requirement"], 1000.0)
        self.assertAlmostEqual(r["expected_net_value"], 455.0)


class TestScannerAndCli(unittest.TestCase):
    def test_demo_scan_alerts(self):
        snap = load_snapshot(ROOT / "examples" / "synthetic_snapshot.json")
        r = scan(snap, bankroll=1000.0, round_to=1.0)
        self.assertEqual(r["data_label"], "synthetic_sample")
        self.assertFalse(r["placed_bets"])
        types = {a["type"] for a in r["alerts"]}
        self.assertIn("arbitrage", types)
        self.assertIn("positive_ev", types)
        self.assertIsNotNone(r["alert_expires_at"])

    def test_missing_reference_unavailable_not_faked(self):
        snap = {"markets": [{"event": "X vs Y", "books": [
            {"book": "A", "outcomes": {"X": -110, "Y": -110}}]}]}
        r = scan(snap)
        self.assertIn("unavailable", r["markets"][0]["reference"])
        self.assertEqual(r["alerts_found"], 0)

    def test_cli_demo_and_errors(self):
        ok = subprocess.run([sys.executable, "-m", "arbscanner", "demo"],
                            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        out = json.loads(ok.stdout)
        self.assertTrue(out["demo"])
        bad = subprocess.run([sys.executable, "-m", "arbscanner", "scan",
                              "no-such-file.json"],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)
        self.assertNotIn("Traceback", bad.stderr)
        secret = subprocess.run(
            [sys.executable, "-m", "arbscanner", "convert",
             "api_key=FAKESECRETVALUE123"],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(secret.returncode, 2)
        self.assertNotIn("FAKESECRETVALUE123",
                         secret.stdout + secret.stderr)


if __name__ == "__main__":
    unittest.main()
