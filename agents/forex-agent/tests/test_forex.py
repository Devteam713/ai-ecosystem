"""Hand-checked math tests. Run: python3 -m unittest discover -s tests -v"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from forex import journal
from forex.correlation import correlation_matrix, pearson
from forex.pairs import (margin, pip_size, pip_value, position_size,
                         spread_cost, swap_cost, swap_for_dates)
from forex.sessions import is_open, overlaps, sessions_at


class TestPipValue(unittest.TestCase):
    def test_eurusd_standard_usd_account(self):
        # 100,000 units x 0.0001 = $10/pip; mini $1, micro $0.10.
        r = pip_value("EURUSD", 1.0, "USD")
        self.assertEqual(r["pip_value"], 10.0)
        self.assertEqual(r["pip_value_mini_lot"], 1.0)
        self.assertEqual(r["pip_value_micro_lot"], 0.1)
        self.assertEqual(pip_value("EUR/USD", 0.2, "USD")["pip_value"], 2.0)

    def test_usdjpy_pip_and_conversion(self):
        # JPY pip 0.01: 100,000 x 0.01 = 1,000 JPY/pip; at 150.00 with a
        # USD account (account == base) conversion = 1/150 -> $6.6667.
        self.assertEqual(pip_size("USDJPY"), 0.01)
        self.assertEqual(pip_size("EURUSD"), 0.0001)
        r = pip_value("USDJPY", 1.0, "USD", price=150.0)
        self.assertEqual(r["pip_value_per_standard_lot_quote"], 1000.0)
        self.assertAlmostEqual(r["pip_value"], 6.6667, places=4)

    def test_cross_pair_needs_supplied_conversion(self):
        # EURGBP, USD account: neither base nor quote -> must supply.
        with self.assertRaises(ValueError):
            pip_value("EURGBP", 1.0, "USD")
        # Supplied 1.27 USD per GBP: 100,000 x 0.0001 x 1.27 = $12.70.
        r = pip_value("EURGBP", 1.0, "USD", conversion_rate=1.27)
        self.assertEqual(r["pip_value"], 12.7)


class TestSizingMarginSpreadSwap(unittest.TestCase):
    def test_position_sizing(self):
        # $10,000 x 1% = $100 risk; 50-pip stop x $10/pip/std lot
        # -> 100 / 500 = 0.20 standard lots = 20 micro lots.
        r = position_size("EURUSD", 10000, 1.0, 50, "USD")
        self.assertEqual(r["risk_amount"], 100.0)
        self.assertEqual(r["lots_exact"], 0.2)
        self.assertEqual(r["lots_rounded_down_micro"], 0.2)
        self.assertEqual(r["micro_lots_rounded"], 20)
        self.assertEqual(r["actual_risk_at_stop_rounded"], 100.0)

    def test_sizing_rounds_down(self):
        # $10,000 x 1% = $100; 30-pip stop -> 0.3333 lots -> 0.33 (risk $99).
        r = position_size("EURUSD", 10000, 1.0, 30, "USD")
        self.assertEqual(r["lots_rounded_down_micro"], 0.33)
        self.assertEqual(r["actual_risk_at_stop_rounded"], 99.0)

    def test_margin(self):
        # 1 std EURUSD at 1.10 = $110,000 notional; 100:1 -> $1,100 margin.
        # Equity $10,000 -> free $8,900, level 10000/1100 = 909.09%.
        r = margin("EURUSD", 1.0, 1.10, 100, "USD", equity=10000)
        self.assertEqual(r["notional_account_currency"], 110000.0)
        self.assertEqual(r["required_margin"], 1100.0)
        self.assertEqual(r["free_margin"], 8900.0)
        self.assertEqual(r["margin_level_pct"], 909.09)

    def test_spread_cost(self):
        # 1.2 pips x $2/pip (0.2 lots) = $2.40.
        self.assertEqual(
            spread_cost("EURUSD", 0.2, 1.2, "USD")["spread_cost"], 2.4)

    def test_swap_triple_wednesday(self):
        # 0.2 lots, -$0.50... in pips: -0.5 pips/night x $2/pip = -$1/night.
        # 3 nights incl. 1 Wednesday triple -> multiplier 5 -> -$5.00.
        r = swap_cost("EURUSD", 0.2, "long", swap_long_pips=-0.5, nights=3,
                      wednesday_rollovers=1, account_currency="USD")
        self.assertEqual(r["night_multiplier"], 5)
        self.assertEqual(r["swap_total"], -5.0)
        # Without triple: 3 nights -> -$3.00. Short side uses its own figure.
        r2 = swap_cost("EURUSD", 0.2, "short", swap_short_pips=0.3, nights=3,
                       wednesday_rollovers=1, triple_wednesday=False,
                       account_currency="USD")
        self.assertEqual(r2["swap_total"], 1.8)
        with self.assertRaises(ValueError):  # swap figure never guessed
            swap_cost("EURUSD", 0.2, "long", account_currency="USD")

    def test_swap_for_dates_counts_wednesday(self):
        # Mon 2026-01-05 -> Thu 2026-01-08: 3 nights, Wed 2026-01-07 inside.
        r = swap_for_dates("EURUSD", 0.2, "long", "2026-01-05", "2026-01-08",
                           swap_long_pips=-0.5, account_currency="USD")
        self.assertEqual((r["nights"], r["wednesday_rollovers"]), (3, 1))
        self.assertEqual(r["swap_total"], -5.0)


class TestSessions(unittest.TestCase):
    def test_open_checks_and_overlap(self):
        # 14:30 UTC: London (08-17) + New York (13-22) open; Tokyo closed.
        self.assertTrue(is_open("london", "14:30"))
        self.assertTrue(is_open("new_york", "14:30"))
        self.assertFalse(is_open("tokyo", "14:30"))
        self.assertTrue(is_open("sydney", "23:00"))   # wraps midnight
        self.assertTrue(is_open("sydney", "03:00"))
        self.assertFalse(is_open("sydney", "12:00"))
        ov = {tuple(o["sessions"]): o["overlap_utc"] for o in overlaps()}
        self.assertEqual(ov[("london", "new_york")], ["13:00-17:00 UTC"])
        self.assertEqual(sessions_at("14:30")["open"],
                         ["london", "new_york"])


class TestCorrelation(unittest.TestCase):
    def test_perfect_and_anti(self):
        self.assertAlmostEqual(pearson([1, 2, 3, 4], [2, 4, 6, 8]), 1.0)
        self.assertAlmostEqual(pearson([1, 2, 3, 4], [8, 6, 4, 2]), -1.0)
        self.assertIsNone(pearson([1, 1, 1], [1, 2, 3]))  # zero variance

    def test_matrix_from_csv_and_json(self):
        with tempfile.TemporaryDirectory() as td:
            csv_path = Path(td) / "p.csv"
            csv_path.write_text(
                "# SYNTHETIC test fixture\ndate,EURUSD,GBPUSD\n"
                "2026-01-01,1.0,2.0\n2026-01-02,2.0,4.0\n"
                "2026-01-03,3.0,6.0\n2026-01-04,4.0,8.0\n")
            r = correlation_matrix(csv_path, basis="price")
            self.assertEqual(r["data_label"], "SYNTHETIC SAMPLE DATA")
            self.assertEqual(r["correlation"]["EURUSD"]["GBPUSD"], 1.0)
            json_path = Path(td) / "p.json"
            json_path.write_text(json.dumps(
                {"EURUSD": [1, 2, 3, 4], "USDCHF": [8, 6, 4, 2]}))
            r2 = correlation_matrix(json_path, basis="price")
            self.assertEqual(r2["correlation"]["EURUSD"]["USDCHF"], -1.0)


class TestJournal(unittest.TestCase):
    def test_paper_pnl_incl_spread_and_swap(self):
        # Long 0.2 EURUSD 1.1000 -> 1.1050 = +50 pips x $2/pip = $100 gross.
        # Spread 1.2 pips = $2.40; swap -0.5 pips x $2 x 2 nights = -$2.00.
        # Net = 100 - 2.40 - 2.00 = $95.60.
        with tempfile.TemporaryDirectory() as td:
            jf = str(Path(td) / "j.json")
            t = journal.add_trade(jf, "EURUSD", "long", 0.2, 1.1000,
                                  account_currency="USD", spread_pips=1.2,
                                  swap_pips_per_night=-0.5)
            self.assertEqual(t["status"], "open")
            closed = journal.close_trade(jf, t["id"], 1.1050, nights=2)
            self.assertEqual(closed["pnl"]["pips_moved_in_favour"], 50.0)
            self.assertEqual(closed["pnl"]["gross"], 100.0)
            self.assertEqual(closed["pnl"]["spread_cost"], 2.4)
            self.assertEqual(closed["pnl"]["swap_total"], -2.0)
            self.assertEqual(closed["pnl"]["net"], 95.6)
            s = journal.summary(jf)
            self.assertEqual(s["by_account_currency"]["USD"]["net"], 95.6)
            self.assertEqual(s["by_account_currency"]["USD"]["win_rate_pct"],
                             100.0)
            with self.assertRaises(ValueError):  # double close refused
                journal.close_trade(jf, t["id"], 1.1060)

    def test_short_pnl_sign(self):
        # Short USDJPY 0.1 lots at 150.00 -> 149.50 = +50 pips (0.01 pip).
        # Pip value 0.1 x 1000/150 = $0.6667 -> gross $33.33, no costs.
        with tempfile.TemporaryDirectory() as td:
            jf = str(Path(td) / "j.json")
            t = journal.add_trade(jf, "USDJPY", "short", 0.1, 150.0,
                                  account_currency="USD")
            closed = journal.close_trade(jf, t["id"], 149.50)
            self.assertEqual(closed["pnl"]["pips_moved_in_favour"], 50.0)
            self.assertEqual(closed["pnl"]["net"], 33.33)


class TestCliAndTools(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "forex", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_cli_subcommands_and_errors(self):
        r = self.run_cli("pip", "EURUSD", "--account", "USD")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["pip_value"], 10.0)
        r = self.run_cli("size", "EURUSD", "--balance", "10000",
                         "--risk-pct", "1", "--stop-pips", "50")
        self.assertEqual(json.loads(r.stdout)["lots_rounded_down_micro"], 0.2)
        r = self.run_cli("sessions", "--at", "14:30")
        self.assertEqual(json.loads(r.stdout)["open"], ["london", "new_york"])
        r = self.run_cli("correlation",
                         "examples/synthetic_prices.csv")
        out = json.loads(r.stdout)
        self.assertEqual(out["data_label"], "SYNTHETIC SAMPLE DATA")
        self.assertIn("EURUSD", out["correlation"])
        r = self.run_cli("pip", "EURGBP", "--account", "USD")  # no conversion
        self.assertEqual(r.returncode, 2)
        self.assertIn("error:", r.stderr)

    def test_demo_is_labeled_synthetic(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)
        self.assertTrue(out["paper_only"])
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(out["paper_journal_demo_trade"]["pnl"]["net"], 95.6)

    def test_langchain_tools_plain_functions(self):
        from forex.langchain_tools import (TOOLS, SYSTEM_PROMPT,
                                           calculate_pip_value,
                                           session_status)
        self.assertEqual(len(TOOLS), 7)
        self.assertIn("PAPER ONLY", SYSTEM_PROMPT)
        # Plain functions when langchain_core absent; @tool objects have
        # .invoke when present -- support both.
        def call(fn, **kw):
            return fn.invoke(kw) if hasattr(fn, "invoke") else fn(**kw)
        self.assertEqual(json.loads(call(
            calculate_pip_value, pair="EURUSD"))["pip_value"], 10.0)
        self.assertIn("london", json.loads(call(
            session_status, utc_time="14:30"))["open"])


if __name__ == "__main__":
    unittest.main()
