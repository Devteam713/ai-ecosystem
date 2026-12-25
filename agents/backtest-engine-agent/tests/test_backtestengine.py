import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backtestengine.core import (InputError, backtest, parse_bars, signals,
                                 synthetic_bars, validate_params, walk_forward)

def bars_from(closes):
    return [{"ts": i, "open": c, "high": c*1.01, "low": c*0.99, "close": c,
             "volume": 100} for i, c in enumerate(closes)]

class TestEngine(unittest.TestCase):
    def test_all_strategies_run(self):
        bars = synthetic_bars(300)
        for name in ("ma_cross", "rsi_reversion", "breakout", "vwap_trend", "momentum"):
            r = backtest(name, {}, bars)
            self.assertTrue(r["paper_only"]); self.assertFalse(r["orders_placed"])
            self.assertIn("expectancy_pct_per_trade", r)
    def test_no_lookahead_signal_uses_past_only(self):
        closes = [100]*40 + [200]
        sig = signals("momentum", {"lookback": 10, "threshold_pct": 2}, bars_from(closes))
        self.assertEqual(sig[-2], 0)   # spike bar not known before it closes
        self.assertEqual(sig[-1], 1)
    def test_fees_reduce_equity(self):
        bars = synthetic_bars(300)
        free = backtest("ma_cross", {}, bars, fee_bps=0, slippage_bps=0)
        costly = backtest("ma_cross", {}, bars, fee_bps=50, slippage_bps=50)
        self.assertLessEqual(costly["final_equity_multiple"], free["final_equity_multiple"])
    def test_uptrend_ma_wins(self):
        bars = bars_from([100+i for i in range(120)])
        r = backtest("ma_cross", {"fast": 5, "slow": 20}, bars)
        self.assertGreater(r["total_return_pct"], 0)
    def test_walk_forward_oos_only(self):
        wf = walk_forward("ma_cross", [{"fast": 5, "slow": 30}, {"fast": 10, "slow": 50}],
                          synthetic_bars(500), folds=4)
        self.assertEqual(wf["folds"], 4); self.assertEqual(len(wf["detail"]), 4)
        self.assertIn("out-of-sample", wf["note"])
    def test_bad_params(self):
        with self.assertRaises(InputError): validate_params("ma_cross", {"fast": 50, "slow": 10})
        with self.assertRaises(InputError): validate_params("nope", {})
        with self.assertRaises(InputError): validate_params("ma_cross", {"bogus": 1})
    def test_parse_csv_and_json(self):
        csv_text = "open,high,low,close,volume\n100,101,99,100,10\n100,102,99,101,10\n101,103,100,102,10\n"
        self.assertEqual(len(parse_bars(csv_text)), 3)
        self.assertEqual(len(parse_bars(json.dumps(bars_from([1, 2, 3])))), 3)
    def test_parse_rejects_bad(self):
        with self.assertRaises(InputError): parse_bars("")
        with self.assertRaises(InputError): parse_bars('[{"open":-1,"high":1,"low":1,"close":1}]'*1)
        with self.assertRaises(InputError): parse_bars("api_key=sk-1234567890abcdefghij")
    def test_synthetic_deterministic(self):
        self.assertEqual(synthetic_bars(50), synthetic_bars(50))
    def test_cli_demo(self):
        root = Path(__file__).resolve().parent.parent
        p = subprocess.run([sys.executable, "-m", "backtestengine", "demo"],
                           cwd=root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["synthetic_sample"])
    def test_cli_bad_input_exit2(self):
        root = Path(__file__).resolve().parent.parent
        p = subprocess.run([sys.executable, "-m", "backtestengine", "run", "nope", "missing.csv"],
                           cwd=root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2); self.assertNotIn("Traceback", p.stderr)

if __name__ == "__main__":
    unittest.main()

class TestCleverFox(unittest.TestCase):
    def _data(self):
        import datetime
        data = {}
        for s in ("AAA", "BBB"):
            bars, price = [], 100.0
            for i in range(200):
                # rise, dip 15%, recover +30%, repeat-ish
                phase = i % 80
                price = 100 + phase*0.5 if phase < 40 else 120-(phase-40)*0.75 if phase < 60 else 105+(phase-60)*1.5
                d = (datetime.date(2024,1,1)+datetime.timedelta(days=i)).isoformat()
                bars.append({"date": d, "open": price, "high": price*1.01,
                             "low": price*0.99, "close": price, "volume": 100})
            data[s] = bars
        return data
    def test_simulate_runs_paper(self):
        from backtestengine.cleverfox import simulate
        r = simulate(self._data())
        self.assertTrue(r["paper_only"]); self.assertFalse(r["orders_placed"])
        self.assertIn("max_drawdown_pct", r["metrics"])
        self.assertIn("sharpe", r["metrics"])
    def test_watchlist_15(self):
        from backtestengine.cleverfox import WATCHLIST
        self.assertEqual(len(WATCHLIST), 15); self.assertIn("NVDA", WATCHLIST)
    def test_variants_ranked(self):
        from backtestengine.cleverfox import variants
        rows = variants(self._data())
        self.assertGreaterEqual(len(rows), 10)
        self.assertTrue(any(r["variant"] == "vol_scaled_sizing" for r in rows))
        self.assertTrue(any(r["variant"] == "vix_max_30" for r in rows))
