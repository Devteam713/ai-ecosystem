import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from opportunityscanner.core import (GRIDS, failed_legs, proven, rank_score,
                                     render_markdown, scan, scan_symbol)
from opportunityscanner.engine import (InputError, backtest, signals,
                                       synthetic_bars, validate_params)

def row(**kw):
    base = {"oos_win_rate_pct": 80.0, "oos_expectancy_pct": 1.0,
            "oos_profit_factor": 1.5, "oos_trades": 60}
    base.update(kw); return base

class TestProvenGate(unittest.TestCase):
    def test_all_legs_pass(self):
        self.assertTrue(proven(row())); self.assertEqual(failed_legs(row()), [])
    def test_win_rate_alone_not_proven(self):
        self.assertFalse(proven(row(oos_expectancy_pct=-0.5)))
        self.assertFalse(proven(row(oos_profit_factor=1.1)))
        self.assertFalse(proven(row(oos_trades=49)))
        self.assertFalse(proven(row(oos_win_rate_pct=74.9)))
        self.assertFalse(proven(row(oos_win_rate_pct=None)))
    def test_failed_legs_named(self):
        legs = failed_legs(row(oos_trades=9, oos_win_rate_pct=66.7))
        self.assertEqual(len(legs), 2)
    def test_rank_shrinks_small_samples(self):
        big = row(oos_expectancy_pct=1.0, oos_trades=100)
        small = row(oos_expectancy_pct=1.0, oos_trades=5)
        self.assertGreater(rank_score(big), rank_score(small))

class TestDipBuy(unittest.TestCase):
    def test_params_validated(self):
        p = validate_params("dip_buy", {})
        self.assertEqual(p["dip_pct"], 10.0)
        with self.assertRaises(InputError):
            validate_params("dip_buy", {"dip_pct": 0})
        with self.assertRaises(InputError):
            validate_params("dip_buy", {"bogus": 1})
    def test_signal_only_after_dip(self):
        bars = synthetic_bars(600)
        sig = signals("dip_buy", {}, bars)
        self.assertTrue(set(sig) <= {0, 1})
        r = backtest("dip_buy", {}, bars)
        self.assertTrue(r["paper_only"]); self.assertFalse(r["orders_placed"])

class TestScan(unittest.TestCase):
    def test_synthetic_scan_shape(self):
        r = scan(live=False, crypto={"BTC": "XBTUSD"}, equities=["NVDA"])
        self.assertTrue(r["paper_only"]); self.assertFalse(r["orders_placed"])
        self.assertEqual(r["universe"]["symbols_scanned"], 2)
        self.assertEqual(r["strategy_variants_per_symbol"],
                         sum(len(g) for g in GRIDS.values()))
        self.assertIn("dip_buy", GRIDS)
        for c in r["top_candidates"]:
            self.assertIn("oos_max_drawdown_pct", c)
            self.assertIn("symbol_volatility_ann_pct", c)
            self.assertEqual(c["proven"], proven(c))
    def test_unavailable_fail_closed(self):
        r = scan(live=False, crypto={}, equities=["NVDA"],
                 bars_by_symbol={"NVDA": synthetic_bars(50)})
        self.assertEqual(r["universe"]["symbols_scanned"], 0)
        self.assertEqual(len(r["unavailable"]), 1)
        self.assertIn("Nothing clears", r["verdict"])
    def test_supplied_bars(self):
        rows = scan_symbol("TEST", synthetic_bars(600), "equity", "supplied")
        self.assertEqual(len(rows), len(GRIDS))
        self.assertTrue(all(x["data"] == "supplied" for x in rows))
    def test_markdown_honest(self):
        md = render_markdown(scan(live=False, crypto={"BTC": "XBTUSD"},
                                  equities=[]))
        self.assertIn("for Erik", md); self.assertIn("Paper-only", md)
        self.assertIn("multiple", md.lower())
        self.assertIn("Survivorship", md)
        self.assertNotIn("guaranteed win", md.lower().replace(
            "not a guaranteed win", ""))
        self.assertNotIn("tournament", md.lower())
    def test_cli_demo_and_secret_refusal(self):
        root = Path(__file__).resolve().parent.parent
        p = subprocess.run([sys.executable, "-m", "opportunityscanner", "demo"],
                           cwd=root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["paper_only"])
        secret = "sk-" + "A" * 24
        p = subprocess.run([sys.executable, "-m", "opportunityscanner",
                            "scan", secret],
                           cwd=root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertNotIn(secret, p.stdout + p.stderr)

if __name__ == "__main__":
    unittest.main()
