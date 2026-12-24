import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from optionstrader.cli import main
from optionstrader.langchain_tools import TOOLS, price_option
from optionstrader.positions import PositionsError, evaluate_positions, \
    load_positions
from optionstrader.pricing import black_scholes, greeks, \
    implied_volatility
from optionstrader.risk import risk_report
from optionstrader.strategies import build_strategy, iron_condor, \
    payoff_at_expiry, payoff_summary, payoff_table, single, straddle, \
    vertical

ROOT = Path(__file__).resolve().parent.parent


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestPricing(unittest.TestCase):
    def test_black_scholes_known_reference_value(self):
        # Textbook reference: S=K=100, T=1, r=5%, sigma=20%, q=0.
        self.assertAlmostEqual(
            black_scholes("call", 100, 100, 1, 0.05, 0.20),
            10.450583572185565, places=9)
        self.assertAlmostEqual(
            black_scholes("put", 100, 100, 1, 0.05, 0.20),
            5.573526022256971, places=9)

    def test_put_call_parity(self):
        for spot, strike, years, rate, vol, q in (
                (100, 100, 1, 0.05, 0.20, 0.0),
                (87.5, 95, 0.25, 0.03, 0.35, 0.01),
                (140, 120, 2, 0.01, 0.15, 0.02)):
            call = black_scholes("call", spot, strike, years, rate, vol, q)
            put = black_scholes("put", spot, strike, years, rate, vol, q)
            forward = spot * math.exp(-q * years) \
                - strike * math.exp(-rate * years)
            self.assertAlmostEqual(call - put, forward, places=9)

    def test_greeks_signs_and_magnitudes(self):
        call = greeks("call", 100, 100, 1, 0.05, 0.20)
        put = greeks("put", 100, 100, 1, 0.05, 0.20)
        self.assertTrue(0.5 < call["delta"] < 0.7)     # ~0.6368
        self.assertTrue(-0.5 < put["delta"] < -0.3)    # ~-0.3632
        self.assertAlmostEqual(call["delta"] - put["delta"], 1.0, places=6)
        self.assertGreater(call["gamma"], 0)
        self.assertAlmostEqual(call["gamma"], put["gamma"], places=9)
        self.assertLess(call["theta_per_day"], 0)      # long options decay
        self.assertLess(put["theta_per_day"], 0)
        self.assertGreater(call["vega_per_1pct"], 0)
        self.assertAlmostEqual(call["vega"], put["vega"], places=9)
        self.assertGreater(call["rho"], 0)
        self.assertLess(put["rho"], 0)
        # Deep ITM call delta -> 1; far OTM put delta -> 0.
        self.assertGreater(greeks("call", 200, 100, 1, 0.05, 0.2)["delta"],
                           0.99)
        self.assertGreater(greeks("put", 200, 100, 1, 0.05, 0.2)["delta"],
                           -0.01)

    def test_expiry_and_zero_vol_edges(self):
        self.assertEqual(black_scholes("call", 110, 100, 0, 0.05, 0.2), 10)
        self.assertEqual(black_scholes("put", 110, 100, 0, 0.05, 0.2), 0)
        g = greeks("call", 110, 100, 0, 0.05, 0.2)
        self.assertFalse(g["available"])
        self.assertIsNone(g["gamma"])
        with self.assertRaises(ValueError):
            black_scholes("call", -100, 100, 1, 0.05, 0.2)
        with self.assertRaises(ValueError):
            black_scholes("straddle", 100, 100, 1, 0.05, 0.2)


class TestImpliedVolatility(unittest.TestCase):
    def test_iv_round_trip(self):
        for kind, true_vol in (("call", 0.20), ("put", 0.45),
                               ("call", 0.08)):
            price = black_scholes(kind, 100, 105, 0.5, 0.03, true_vol)
            solved = implied_volatility(kind, price, 100, 105, 0.5, 0.03)
            self.assertTrue(solved["available"], solved)
            self.assertAlmostEqual(solved["implied_volatility"], true_vol,
                                   places=6)

    def test_iv_failure_reporting(self):
        # Below intrinsic/no-arbitrage lower bound: no vol reproduces it.
        bad = implied_volatility("call", 0.01, 120, 100, 1, 0.05)
        self.assertFalse(bad["available"])
        self.assertIsNone(bad["implied_volatility"])
        self.assertIn("no-arbitrage", bad["reason"])
        # Above the spot bound.
        bad2 = implied_volatility("call", 150, 100, 100, 1, 0.05)
        self.assertFalse(bad2["available"])
        # At expiry IV is undefined, said plainly.
        bad3 = implied_volatility("put", 5, 95, 100, 0, 0.05)
        self.assertFalse(bad3["available"])
        self.assertIn("expiry", bad3["reason"])


class TestStrategies(unittest.TestCase):
    def test_iron_condor_max_profit_loss_breakevens(self):
        legs = iron_condor(90, 95, 105, 110, 0.50, 1.50, 1.50, 0.50)
        s = payoff_summary(legs)
        self.assertEqual(s["net_premium"], -200.0)   # $2.00 credit/share
        self.assertEqual(s["net_premium_type"], "credit")
        self.assertEqual(s["max_profit"], 200.0)
        self.assertEqual(s["max_loss"], -300.0)      # $5 wing - $2 credit
        self.assertEqual(s["breakevens"], [93.0, 107.0])
        self.assertTrue(s["defined_risk"])
        self.assertFalse(s["unlimited_loss"])
        self.assertEqual(payoff_at_expiry(legs, 100), 200.0)
        self.assertEqual(payoff_at_expiry(legs, 80), -300.0)
        self.assertEqual(payoff_at_expiry(legs, 120), -300.0)

    def test_single_and_vertical_and_straddle(self):
        long_call = payoff_summary(single("call", "long", 100, 3.0))
        self.assertEqual(long_call["max_loss"], -300.0)
        self.assertIsNone(long_call["max_profit"])
        self.assertTrue(long_call["unlimited_profit"])
        self.assertEqual(long_call["breakevens"], [103.0])

        spread = payoff_summary(vertical("call", 100, 110, 4.0, 1.5))
        self.assertEqual(spread["net_premium"], 250.0)  # debit
        self.assertEqual(spread["max_profit"], 750.0)
        self.assertEqual(spread["max_loss"], -250.0)
        self.assertEqual(spread["breakevens"], [102.5])

        strad = payoff_summary(straddle(100, 3.0, 2.8))
        self.assertEqual(strad["max_loss"], -580.0)
        self.assertEqual(strad["breakevens"], [94.2, 105.8])

    def test_payoff_table_and_builder_validation(self):
        legs = build_strategy("strangle", [95, 105], [1.2, 1.1])
        table = payoff_table(legs, 85, 115, 7)
        self.assertEqual(len(table), 7)
        self.assertEqual(table[3]["spot_at_expiry"], 100.0)
        self.assertEqual(table[3]["payoff"], -230.0)
        with self.assertRaises(ValueError):
            build_strategy("iron_condor", [95, 90, 105, 110],
                           [1, 1, 1, 1])  # strikes out of order
        with self.assertRaises(ValueError):
            build_strategy("vertical", [100], [1, 1])  # wrong counts
        with self.assertRaises(ValueError):
            build_strategy("butterfly", [90, 100, 110], [1, 2, 1])


class TestRisk(unittest.TestCase):
    def test_naked_short_call_flagged_unlimited(self):
        report = risk_report(single("call", "short", 110, 1.50),
                             account_size=10000)
        self.assertTrue(report["unlimited_loss"])
        self.assertFalse(report["defined_risk"])
        self.assertIsNone(report["max_loss"])
        self.assertIsNone(report["max_loss_pct_of_account"])
        joined = " ".join(report["warnings"])
        self.assertIn("UNLIMITED LOSS", joined)
        self.assertIn("NAKED SHORT CALL", joined)
        self.assertIn("ASSIGNMENT", joined)

    def test_defined_risk_condor_and_short_put_note(self):
        condor = iron_condor(90, 95, 105, 110, 0.50, 1.50, 1.50, 0.50)
        report = risk_report(condor, account_size=10000)
        self.assertTrue(report["defined_risk"])
        self.assertEqual(report["max_loss_pct_of_account"], 3.0)
        self.assertNotIn("UNLIMITED", " ".join(report["warnings"]))
        short_put = risk_report(single("put", "short", 100, 2.0))
        self.assertFalse(short_put["unlimited_loss"])  # finite, to zero
        self.assertEqual(short_put["max_loss"], -9800.0)
        self.assertIn("SHORT PUT", " ".join(short_put["warnings"]))


class TestPositions(unittest.TestCase):
    def test_paper_positions_pnl_and_missing_fields(self):
        book = load_positions(ROOT / "examples" / "synthetic_positions.json")
        self.assertTrue(book["synthetic_sample"])
        result = evaluate_positions(book, spot=100, volatility=0.20,
                                    rate=0.03)
        self.assertEqual(result["position_count"], 6)
        # Long 100 call @2.40 expires worthless at spot 100; condor legs
        # net +200; incomplete position excluded, coverage says so.
        self.assertEqual(result["totals"]["expiry_pnl"], -40.0)
        self.assertEqual(result["totals"]["expiry_coverage"],
                         "5/6 positions")
        incomplete = result["positions"][-1]
        self.assertFalse(incomplete["available"])
        self.assertIn("premium", incomplete["reason"])
        self.assertTrue(all(p["mark_to_model"]["available"]
                            for p in result["positions"][:5]))

    def test_positions_unavailable_without_inputs(self):
        book = {"label": "", "synthetic_sample": False, "positions": [
            {"underlying": "XYZ", "kind": "call", "side": "long",
             "strike": 50, "premium": 1.0}]}
        result = evaluate_positions(book)  # no spot at all
        row = result["positions"][0]
        self.assertFalse(row["expiry"]["available"])
        self.assertIsNone(result["totals"]["expiry_pnl"])
        result2 = evaluate_positions(book, spot=55)  # spot but no vol/time
        self.assertEqual(result2["positions"][0]["expiry"]["pnl"], 400.0)
        self.assertFalse(result2["positions"][0]["mark_to_model"]
                         ["available"])
        with tempfile.TemporaryDirectory() as t:
            bad = Path(t) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            with self.assertRaises(PositionsError):
                load_positions(bad)
            with self.assertRaises(PositionsError):
                load_positions(Path(t) / "missing.json")


class TestCliAndTools(unittest.TestCase):
    def test_cli_subcommands_and_exit_codes(self):
        code, out, _ = run_cli(["price", "--kind", "call", "--spot", "100",
                                "--strike", "100", "--years", "1",
                                "--rate", "0.05", "--volatility", "0.2"])
        self.assertEqual(code, 0)
        self.assertAlmostEqual(json.loads(out)["price"], 10.450584,
                               places=5)

        code, out, _ = run_cli(["strategy", "--strategy", "iron_condor",
                                "--strikes", "90,95,105,110",
                                "--premiums", "0.5,1.5,1.5,0.5"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["summary"]["max_profit"], 200.0)
        self.assertIn("PAPER", payload["paper_only"])

        code, out, _ = run_cli(["iv", "--kind", "call", "--spot", "120",
                                "--strike", "100", "--years", "1",
                                "--rate", "0.05", "--market-price", "0.01"])
        self.assertEqual(code, 0)  # unavailable is in-band, not an error
        self.assertFalse(json.loads(out)["available"])

        code, _, err = run_cli(["price", "--kind", "call", "--spot", "-5",
                                "--strike", "100", "--years", "1"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_demo_synthetic_and_paper_labeled(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertIn("PAPER", demo["paper_only"])
        self.assertTrue(demo["naked_short_call_110_risk"]
                        ["unlimited_loss"])
        self.assertAlmostEqual(
            demo["iv_round_trip_from_call_price"]["implied_volatility"],
            0.20, places=5)

    def test_langchain_tools_plain_functions(self):
        self.assertEqual(len(TOOLS), 4)
        fn = getattr(price_option, "func", price_option)
        payload = json.loads(fn("call", 100, 100, 1, 0.05, 0.20))
        self.assertAlmostEqual(payload["price"], 10.450584, places=5)


if __name__ == "__main__":
    unittest.main()
