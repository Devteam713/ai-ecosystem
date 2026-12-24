import io
import json
import math
import statistics
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from stocksetf.backtest import dca_vs_lump
from stocksetf.cli import main
from stocksetf.ingest import (IngestError, load_holdings, load_prices,
                              load_transactions)
from stocksetf.langchain_tools import TOOLS, SYSTEM_PROMPT
from stocksetf.portfolio import allocation, dividends, expense_drag
from stocksetf.rebalance import parse_targets, rebalance_plan
from stocksetf.report import analyze, render_markdown
from stocksetf.risk import risk_metrics
from stocksetf.taxlots import fifo_realized

ROOT = Path(__file__).resolve().parent.parent

HOLDINGS = """ticker,shares,price,sector,annual_dividend_per_share,expense_ratio_pct,asset_type
AAA,10,100,Tech,2.00,0,stock
BBB,20,50,Health,1.00,0.10,ETF
"""
# AAA value 1000, BBB value 1000, total 2000.


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.holdings = load_holdings(
            write(self.tmp.name, "h.csv", "# SYNTHETIC\n" + HOLDINGS))

    def tearDown(self):
        self.tmp.cleanup()


class TestIngest(TmpCase):
    def test_synthetic_label_and_aliases(self):
        self.assertTrue(self.holdings.synthetic)
        path = write(self.tmp.name, "a.json", json.dumps({"holdings": [
            {"Symbol": "xyz", "Qty": 5, "Last Price": "$20.50"}]}))
        ds = load_holdings(path)
        self.assertEqual(ds.rows[0]["ticker"], "XYZ")
        self.assertEqual(ds.rows[0]["price"], 20.50)

    def test_missing_required_and_map_errors(self):
        path = write(self.tmp.name, "x.csv", "ticker,shares\nAAA,1\n")
        with self.assertRaises(IngestError):
            load_holdings(path)
        with self.assertRaises(IngestError):
            load_holdings(write(self.tmp.name, "y.csv", HOLDINGS),
                          map_override="price=nope")


class TestPortfolio(TmpCase):
    def test_allocation_and_sector(self):
        a = allocation(self.holdings)
        self.assertEqual(a["total_value"], 2000.0)
        weights = {h["ticker"]: h["weight_pct"] for h in a["holdings"]}
        self.assertEqual(weights, {"AAA": 50.0, "BBB": 50.0})
        sectors = {s["sector"]: s["weight_pct"]
                   for s in a["sector_exposure"]}
        self.assertEqual(sectors, {"Tech": 50.0, "Health": 50.0})

    def test_dividend_yield_income_projection(self):
        # income = 10*2 + 20*1 = 40; yield 40/2000 = 2%
        d = dividends(self.holdings, years=3, growth_pct=10.0)
        self.assertEqual(d["portfolio"]["annual_income"], 40.0)
        self.assertEqual(d["portfolio"]["portfolio_yield_pct"], 2.0)
        years = d["income_projection"]["years"]
        self.assertEqual([y["projected_income"] for y in years],
                         [40.0, 44.0, 48.4])
        self.assertAlmostEqual(years[-1]["cumulative_income"], 132.4)

    def test_expense_drag_annual_and_horizon(self):
        # BBB drag = 1000 * 0.10% = 1.00/yr; weighted = 1/2000 = 0.05%
        e = expense_drag(self.holdings, years=10, gross_return_pct=5.0)
        self.assertEqual(e["portfolio"]["annual_drag_dollars"], 1.0)
        self.assertAlmostEqual(
            e["portfolio"]["weighted_expense_ratio_pct"], 0.05, places=6)
        hz = e["horizon_drag"]
        expected = 2000 * 1.05 ** 10 - 2000 * (1.05 - 0.0005) ** 10
        self.assertAlmostEqual(hz["cumulative_drag_dollars"], expected,
                               places=2)
        # No assumption supplied -> horizon unavailable, never assumed.
        e2 = expense_drag(self.holdings)
        self.assertFalse(e2["horizon_drag"]["available"])

    def test_missing_dividend_expense_sector_unavailable(self):
        ds = load_holdings(write(self.tmp.name, "m.csv",
                                 "ticker,shares,price\nAAA,10,100\n"))
        self.assertFalse(dividends(ds)["portfolio"]["available"])
        self.assertFalse(expense_drag(ds)["portfolio"]["available"])
        self.assertFalse(allocation(ds)["sector_exposure"]["available"])


class TestBacktestRisk(unittest.TestCase):
    def series(self, prices):
        return [(date(2025, 1 + i, 1), p) for i, p in enumerate(prices)]

    def test_dca_vs_lump_known_series(self):
        # Prices 100, 50, 100; amount 300.
        # Lump: 3 shares -> 300. DCA: 100/100+100/50+100/100 = 4 -> 400.
        r = dca_vs_lump(self.series([100, 50, 100]), amount=300)
        self.assertEqual(r["lump_sum"]["end_value"], 300.0)
        self.assertEqual(r["lump_sum"]["return_pct"], 0.0)
        self.assertEqual(r["dca"]["shares"], 4.0)
        self.assertEqual(r["dca"]["end_value"], 400.0)
        self.assertAlmostEqual(r["dca"]["return_pct"], 33.3333, places=3)
        self.assertEqual(r["difference_dca_minus_lump_end_value"], 100.0)
        self.assertTrue(r["paper_only"])

    def test_dca_fee_and_validation(self):
        r = dca_vs_lump(self.series([100, 100]), amount=200,
                        fee_per_trade=10)
        self.assertEqual(r["lump_sum"]["shares"], 1.9)
        self.assertEqual(r["dca"]["fees_paid"], 20.0)
        with self.assertRaises(ValueError):
            dca_vs_lump(self.series([100, 100]), amount=0)

    def test_sharpe_volatility_known_series(self):
        # Returns: +10%, -10%, +10% monthly.
        prices = [100, 110, 99, 108.9]
        r = risk_metrics(self.series(prices), risk_free_pct=0.0,
                         periods_per_year=12)
        rets = [0.10, -0.10, 0.10]
        mean, sd = statistics.fmean(rets), statistics.stdev(rets)
        self.assertAlmostEqual(r["volatility_annualized_pct"],
                               sd * math.sqrt(12) * 100, places=3)
        self.assertAlmostEqual(r["sharpe_ratio"]["value"],
                               mean / sd * math.sqrt(12), places=3)
        # No risk-free input -> Sharpe unavailable, not assumed.
        r2 = risk_metrics(self.series(prices))
        self.assertFalse(r2["sharpe_ratio"]["available"])
        self.assertFalse(r2["beta"]["available"])

    def test_beta_known_series(self):
        # Asset returns exactly 2x benchmark returns -> beta 2, corr 1.
        bench = self.series([100, 110, 99, 108.9])       # +10,-10,+10%
        asset = self.series([100, 120, 96, 115.2])        # +20,-20,+20%
        r = risk_metrics(asset, benchmark=bench, risk_free_pct=4.0)
        self.assertAlmostEqual(r["beta"]["value"], 2.0, places=3)
        self.assertAlmostEqual(r["beta"]["correlation"], 1.0, places=3)


class TestRebalanceTax(TmpCase):
    def test_rebalance_paper_trades(self):
        # Total 2000; target AAA 75% (1500, +500 = +5 sh), BBB 25% (-500).
        plan = rebalance_plan(self.holdings,
                              parse_targets(text="AAA=75,BBB=25"),
                              tolerance_pct=0)
        trades = {t["ticker"]: t for t in plan["trades"]}
        self.assertEqual(trades["AAA"]["delta_dollars"], 500.0)
        self.assertEqual(trades["AAA"]["delta_shares"], 5.0)
        self.assertEqual(trades["AAA"]["paper_action"], "buy (paper)")
        self.assertEqual(trades["BBB"]["delta_shares"], -10.0)
        self.assertTrue(plan["paper_only"])
        with self.assertRaises(IngestError):
            parse_targets(text="AAA=60,BBB=30")  # sums to 90

    def test_rebalance_unheld_ticker_shares_unavailable(self):
        plan = rebalance_plan(self.holdings,
                              parse_targets(text="AAA=50,NEW=50"),
                              tolerance_pct=0)
        new = [t for t in plan["trades"] if t["ticker"] == "NEW"][0]
        self.assertEqual(new["delta_dollars"], 1000.0)
        self.assertIsNone(new["delta_shares"])
        self.assertTrue(new["delta_shares_unavailable_reason"])

    def test_fifo_gains_known_lots(self):
        txns = load_transactions(write(self.tmp.name, "t.csv",
            "date,ticker,action,shares,price_per_share\n"
            "2023-01-10,CORE,buy,100,60\n"
            "2024-06-10,CORE,buy,100,75\n"
            "2025-02-10,CORE,sell,120,90\n"))
        r = fifo_realized(txns)
        # FIFO: 100*(90-60) long + 20*(90-75) short = 3000 + 300 = 3300.
        self.assertEqual(r["total_realized_gain_estimate"], 3300.0)
        self.assertEqual(r["long_term_gain_estimate"], 3000.0)
        self.assertEqual(r["short_term_gain_estimate"], 300.0)
        self.assertEqual(r["open_lots_remaining"][0]["shares"], 80.0)
        self.assertIn("not tax advice", r["label"])

    def test_fifo_oversell_refused(self):
        txns = load_transactions(write(self.tmp.name, "t2.csv",
            "date,ticker,action,shares,price_per_share\n"
            "2024-01-10,CORE,buy,10,60\n"
            "2024-02-10,CORE,sell,20,90\n"))
        with self.assertRaises(ValueError):
            fifo_realized(txns)


class TestCliReportTools(TmpCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_subcommands_and_exit_codes(self):
        h = write(self.tmp.name, "h.csv", HOLDINGS)
        prices = write(self.tmp.name, "p.csv",
                       "date,price\n2025-01-01,100\n2025-02-01,50\n"
                       "2025-03-01,100\n")
        txns = write(self.tmp.name, "t.csv",
                     "date,ticker,action,shares,price_per_share\n"
                     "2024-01-10,AAA,buy,10,60\n"
                     "2025-02-10,AAA,sell,10,90\n")
        for argv in (["analyze", h], ["allocation", h], ["dividends", h],
                     ["expenses", h, "--years", "10",
                      "--gross-return-pct", "5"],
                     ["backtest", prices, "--amount", "300"],
                     ["risk", prices, "--benchmark", prices,
                      "--risk-free-pct", "4"],
                     ["rebalance", h, "--targets", "AAA=75,BBB=25"],
                     ["taxlots", txns]):
            code, out, _ = self.run_cli(argv)
            self.assertEqual(code, 0, argv)
            json.loads(out)
        code, out, _ = self.run_cli(["report", h])
        self.assertEqual(code, 0)
        self.assertIn("paper only", out)
        code, _, err = self.run_cli(["allocation", "/nope/missing.csv"])
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("error:"))

    def test_demo_synthetic_labeled(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertTrue(demo["paper_only"])
        self.assertEqual(
            demo["analysis"]["allocation"]["total_value"], 36000.0)
        self.assertEqual(
            demo["tax_lots_fifo_estimate"]["total_realized_gain_estimate"],
            3300.0)

    def test_report_and_tools_plain_functions(self):
        md = render_markdown(analyze(self.holdings, gross_return_pct=5.0))
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertIn("no profit promised", md)
        self.assertEqual(len(TOOLS), 5)
        self.assertIn("PAPER ONLY", SYSTEM_PROMPT)
        fn = TOOLS[0]
        result = fn.invoke({"path": str(ROOT / "examples" /
                                        "synthetic_holdings.csv")}) \
            if hasattr(fn, "invoke") else \
            fn(str(ROOT / "examples" / "synthetic_holdings.csv"))
        self.assertEqual(json.loads(result)["allocation"]["total_value"],
                         36000.0)


if __name__ == "__main__":
    unittest.main()
