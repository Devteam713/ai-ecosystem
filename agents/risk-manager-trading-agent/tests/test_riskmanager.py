import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from riskmanager.cli import main
from riskmanager.ingest import IngestError, load_book, load_positions_csv
from riskmanager.langchain_tools import TOOLS, analyze_supplied_book
from riskmanager.risk import (analyze, correlation, drawdown, kill_switch,
                              loss_limits, portfolio_heat)

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text, encoding="utf-8"); return str(p)

POS = [{"symbol": "AAA", "side": "long", "entry": 100, "stop": 95, "qty": 100},
       {"symbol": "BBB", "side": "short", "entry": 50, "stop": 55, "qty": 40}]

class TestRiskManager(unittest.TestCase):
    def test_heat_math(self):
        h = portfolio_heat(POS, 100000)
        self.assertEqual(h["total_open_risk_usd"], 500 + 200)
        self.assertAlmostEqual(h["portfolio_heat_pct"], 0.7)
        self.assertFalse(h["heat_is_lower_bound"])

    def test_stopless_undefined_lower_bound(self):
        h = portfolio_heat(POS + [{"symbol": "CCC", "entry": 10, "qty": 5}], 100000)
        self.assertEqual(h["positions_with_undefined_risk"], ["CCC"])
        self.assertTrue(h["heat_is_lower_bound"])
        self.assertIsNone(h["positions"][-1]["risk_usd"])

    def test_heat_unavailable_without_equity(self):
        self.assertFalse(portfolio_heat(POS, None)["available"])
        self.assertFalse(portfolio_heat([], 1000)["available"])

    def test_correlation_perfect_and_inverse(self):
        r = correlation({"A": [0.01, -0.02, 0.03, 0.0],
                         "B": [0.02, -0.04, 0.06, 0.0],
                         "C": [-0.01, 0.02, -0.03, 0.0]})
        self.assertAlmostEqual(r["matrix"]["A"]["B"], 1.0, places=3)
        self.assertAlmostEqual(r["matrix"]["A"]["C"], -1.0, places=3)
        self.assertFalse(correlation({"A": [0.01, 0.02]})["available"])

    def test_drawdown_and_limit(self):
        curve = [("2026-01-01", 100), ("2026-01-02", 120),
                 ("2026-01-03", 90), ("2026-01-04", 110)]
        dd = drawdown(curve, limit_pct=20)
        self.assertAlmostEqual(dd["max_drawdown_pct"], 25.0)
        self.assertTrue(dd["limit_breached"])
        self.assertAlmostEqual(dd["current_drawdown_pct"], (120 - 110) / 120 * 100, places=3)
        self.assertFalse(drawdown([("2026-01-01", 100)])["available"])

    def test_loss_limits_daily_weekly(self):
        pnl = [("2026-01-05", -3000), ("2026-01-06", 500),
               ("2026-01-07", -1000)]
        r = loss_limits(pnl, 100000, 2.0, 5.0)
        self.assertTrue(r["daily"]["worst_breached"])       # -3000 = -3%
        self.assertFalse(r["weekly"]["worst_breached"])     # -3500 = -3.5%
        self.assertFalse(loss_limits(pnl, None, 2, 5)["available"])

    def test_kill_switch_fires_and_is_paper(self):
        heat = portfolio_heat(
            [{"symbol": "AAA", "entry": 100, "stop": 90, "qty": 1000}], 100000)
        ks = kill_switch(heat=heat, limits={"max_heat_pct": 6.0})
        self.assertTrue(ks["halt_simulated_entries"])       # heat 10% > 6%
        self.assertTrue(ks["paper_only"]); self.assertTrue(ks["executes_nothing"])
        self.assertIn("places no orders", ks["note"])

    def test_kill_switch_quiet_when_within_limits(self):
        heat = portfolio_heat(POS, 100000)
        ks = kill_switch(heat=heat, n_positions=2)
        self.assertFalse(ks["halt_simulated_entries"])

    def test_analyze_missing_parts_unavailable(self):
        r = analyze({"equity": 10000})
        self.assertFalse(r["portfolio_heat"]["available"])
        self.assertFalse(r["correlation"]["available"])
        self.assertIn("executes nothing", r["disclaimer"])

    def test_csv_positions_and_book_errors(self):
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "pos.csv",
                      "# SYNTHETIC\nsymbol,side,entry,stop,qty\nAAA,long,100,95,10\n")
            positions, synthetic = load_positions_csv(p)
            self.assertTrue(synthetic)
            self.assertEqual(positions[0]["entry"], 100.0)
            with self.assertRaises(IngestError):
                load_book(p)

    def test_cli_demo_and_errors(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertTrue(demo["coverage"]["synthetic_sample"])
        self.assertTrue(demo["kill_switch"]["halt_simulated_entries"])
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["analyze", "/nonexistent.json"]), 2)

    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 2)
        r = json.loads(analyze_supplied_book(
            str(ROOT / "examples/synthetic_book.json")))
        self.assertIn("kill_switch", r)

if __name__ == "__main__":
    unittest.main()
