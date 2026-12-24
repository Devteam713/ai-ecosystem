import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cryptoagent.cli import main
from cryptoagent.dca import backtest_dca, plan_dca
from cryptoagent.ingest import IngestError, load_dataset, load_prices
from cryptoagent.portfolio import portfolio
from cryptoagent.rebalance import rebalance
from cryptoagent.report import render_markdown
from cryptoagent.safety import SecretRefused, scan_text
from cryptoagent.stats import price_stats

ROOT = Path(__file__).resolve().parent.parent

# Buy 1 @100 (fee 1), buy 1 @200 (fee 2), sell 1 @300 (fee 3).
TX = """date,asset,side,quantity,price,fee
2026-01-01,BTC,buy,1,100,1
2026-02-01,BTC,buy,1,200,2
2026-03-01,BTC,sell,1,300,3
2026-03-02,ETH,buy,10,10,0
"""


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


class TestPortfolioMath(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "tx.csv", TX))

    def tearDown(self):
        self.tmp.cleanup()

    def test_fifo_realized_and_basis(self):
        # Proceeds 297; FIFO cost = first lot 101 -> realized 196.
        pf = portfolio(self.ds, {"BTC": 250, "ETH": 20})
        btc = pf["assets"]["BTC"]
        self.assertEqual(btc["fifo"]["realized_pnl"], 196.0)
        self.assertEqual(btc["fifo"]["cost_basis_remaining"], 202.0)
        self.assertEqual(btc["quantity"], 1.0)

    def test_average_cost_realized_and_basis(self):
        # Avg unit = 303/2 = 151.5; realized 297-151.5 = 145.5.
        pf = portfolio(self.ds, {"BTC": 250, "ETH": 20})
        btc = pf["assets"]["BTC"]
        self.assertEqual(btc["average"]["unit_cost"], 151.5)
        self.assertEqual(btc["average"]["realized_pnl"], 145.5)
        self.assertEqual(btc["average"]["cost_basis_remaining"], 151.5)

    def test_allocation_sums_100_and_unrealized(self):
        pf = portfolio(self.ds, {"BTC": 250, "ETH": 20})
        # Values 250 + 200 = 450.
        self.assertEqual(pf["totals"]["market_value"], 450.0)
        total_alloc = sum(e["allocation_pct"]
                          for e in pf["assets"].values())
        self.assertAlmostEqual(total_alloc, 100.0, places=3)
        # BTC unrealized FIFO 250-202=48; ETH 200-100=100.
        self.assertEqual(pf["totals"]["unrealized_pnl_fifo"], 148.0)
        self.assertEqual(pf["assets"]["BTC"]["allocation_pct"],
                         round(250 / 450 * 100, 4))

    def test_missing_price_unavailable_never_invented(self):
        pf = portfolio(self.ds, {"BTC": 250})  # no ETH price
        self.assertFalse(pf["assets"]["ETH"]["market_value"]["available"])
        self.assertFalse(pf["totals"]["market_value"]["available"])
        self.assertEqual(pf["totals"]["missing_prices"], ["ETH"])
        self.assertEqual(pf["totals"]["priced_subtotal"], 250.0)
        # Realized P&L needs no current price and stays available.
        self.assertEqual(pf["totals"]["realized_pnl_fifo"], 196.0)

    def test_holdings_snapshot_fifo_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "h.csv", "asset,quantity,avg_cost\nBTC,0.5,40000\n"))
            pf = portfolio(ds, {"BTC": 60000})
            btc = pf["assets"]["BTC"]
            self.assertEqual(pf["input_kind"], "holdings_snapshot")
            self.assertEqual(btc["average"]["cost_basis_remaining"],
                             20000.0)
            self.assertEqual(btc["average"]["unrealized_pnl"], 10000.0)
            self.assertFalse(
                btc["fifo"]["cost_basis_remaining"]["available"])
            self.assertFalse(btc["fifo"]["realized_pnl"]["available"])

    def test_oversell_and_bad_side_are_clean_errors(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "x.csv",
                "date,asset,side,quantity,price\n"
                "2026-01-01,BTC,sell,1,100\n"))
            with self.assertRaises(IngestError):
                portfolio(ds)
            ds = load_dataset(write(
                t, "y.csv",
                "date,asset,side,quantity,price\n"
                "2026-01-01,BTC,transfer,1,100\n"))
            with self.assertRaises(IngestError):
                portfolio(ds)

    def test_json_ingest_and_synthetic_label(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "tx.json", json.dumps({
                "synthetic": True,
                "transactions": [
                    {"date": "2026-01-01", "symbol": "BTC/USD",
                     "type": "buy", "qty": 0.5, "price": "$40,000",
                     "fee": 2}]}))
            ds = load_dataset(path)
            self.assertTrue(ds.synthetic)
            pf = portfolio(ds, {"BTC": 50000})
            self.assertEqual(pf["assets"]["BTC"]["quantity"], 0.5)
            self.assertEqual(pf["totals"]["market_value"], 25000.0)


class TestDcaStatsRebalance(unittest.TestCase):
    def test_dca_plan_fees_and_units(self):
        plan = plan_dca(100, 12, fee_pct=1.0, slippage_pct=0.0,
                        assumed_price=50)
        self.assertEqual(plan["total_contributed"], 1200)
        self.assertEqual(plan["estimated_fees_total"], 12.0)
        self.assertEqual(plan["units"]["per_period"], 99 / 50)
        self.assertEqual(plan["units"]["total"], round(99 / 50 * 12, 8))
        no_price = plan_dca(100, 12)
        self.assertFalse(no_price["units"]["available"])

    def test_dca_backtest_shares_fees_slippage(self):
        series = [{"date": None, "price": p}
                  for p in (100.0, 50.0, 100.0)]
        # $110/buy, 10% fee -> $99 net; slippage 0.
        # Units: 99/100 + 99/50 + 99/100 = 0.99+1.98+0.99 = 3.96.
        bt = backtest_dca(series, 110, fee_pct=10.0)
        self.assertEqual(bt["units_accumulated"], 3.96)
        self.assertEqual(bt["total_contributed"], 330)
        self.assertEqual(bt["total_fees"], 33.0)
        self.assertEqual(bt["final_value"], 396.0)
        self.assertEqual(bt["pnl"], 66.0)
        # Slippage raises effective price, fewer units.
        bt2 = backtest_dca(series, 110, fee_pct=10.0, slippage_pct=100.0)
        self.assertEqual(bt2["units_accumulated"], 1.98)
        self.assertFalse(backtest_dca(series[:1], 100)["available"])

    def test_max_drawdown_and_volatility(self):
        series = [{"date": None, "price": p}
                  for p in (100.0, 120.0, 60.0, 90.0)]
        st = price_stats(series)
        self.assertEqual(st["max_drawdown_pct"], 50.0)  # 120 -> 60
        self.assertEqual(st["max_drawdown_peak"]["price"], 120.0)
        self.assertEqual(st["max_drawdown_trough"]["price"], 60.0)
        self.assertEqual(st["current_drawdown_from_peak_pct"], 25.0)
        self.assertEqual(st["total_return_pct"], -10.0)
        self.assertGreater(st["volatility_per_period_pct"], 0)
        # Annualized needs explicit periods-per-year.
        self.assertFalse(st["annualized_volatility_pct"]["available"])
        st2 = price_stats(series, periods_per_year=52)
        self.assertAlmostEqual(
            st2["annualized_volatility_pct"]["value"],
            st["volatility_per_period_pct"] * 52 ** 0.5, places=3)
        self.assertFalse(price_stats(series[:1])["available"])

    def test_rebalance_deltas_sum_zero_and_fees(self):
        rb = rebalance({"BTC": 8000, "ETH": 2000},
                       {"BTC": 60, "ETH": 40},
                       prices={"BTC": 50000, "ETH": 2500}, fee_pct=0.5)
        deltas = {t["asset"]: t["delta_usd"] for t in rb["trades"]}
        self.assertEqual(deltas, {"BTC": -2000.0, "ETH": 2000.0})
        self.assertAlmostEqual(rb["delta_usd_sum"], 0.0, places=2)
        self.assertEqual(rb["estimated_fees_total"], 20.0)
        eth = [t for t in rb["trades"] if t["asset"] == "ETH"][0]
        self.assertEqual(eth["action"], "buy")
        self.assertEqual(eth["delta_quantity"], 0.8)
        # Fraction targets and a held asset absent from targets (-> 0%).
        rb2 = rebalance({"BTC": 5000, "DOGE": 5000}, {"BTC": 1.0})
        doge = [t for t in rb2["trades"] if t["asset"] == "DOGE"][0]
        self.assertEqual(doge["target_pct"], 0.0)
        self.assertEqual(doge["delta_usd"], -5000.0)
        self.assertFalse(doge["delta_quantity"]["available"])
        with self.assertRaises(ValueError):
            rebalance({"BTC": 100}, {"BTC": 90})


class TestSafetyCliTools(unittest.TestCase):
    def test_secret_shaped_input_refused_never_echoed(self):
        secret_hex = "ab" * 32
        with self.assertRaises(SecretRefused):
            scan_text(f"key is {secret_hex}")
        with tempfile.TemporaryDirectory() as t:
            for name, text in (
                    ("a.csv", "asset,quantity,private_key\nBTC,1,x\n"),
                    ("b.csv", "asset,quantity,note\nBTC,1,"
                              + " ".join(["abandon"] * 12) + "\n"),
                    ("c.csv", f"asset,quantity\nBTC,{secret_hex}\n")):
                with self.assertRaises(SecretRefused, msg=name):
                    load_dataset(write(t, name, text))
            # CLI: secret in an argument -> exit 2, value not echoed.
            err = io.StringIO()
            with redirect_stderr(err):
                code = main(["rebalance", "--values", "BTC=100",
                             "--targets", f"BTC={secret_hex}"])
            self.assertEqual(code, 2)
            self.assertNotIn(secret_hex, err.getvalue())
            self.assertIn("refused", err.getvalue())

    def test_cli_subcommands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            tx = write(t, "tx.csv", TX)
            hist = write(t, "hist.csv",
                         "date,asset,price\n2026-01-01,BTC,100\n"
                         "2026-01-08,BTC,80\n2026-01-15,BTC,120\n")
            cases = [
                ["portfolio", tx, "--price", "BTC=250,ETH=20"],
                ["dca-plan", "--amount", "100", "--periods", "12",
                 "--fee-pct", "0.5"],
                ["dca-backtest", hist, "--amount", "100"],
                ["stats", hist, "--periods-per-year", "52"],
                ["rebalance", tx, "--price", "BTC=250,ETH=20",
                 "--targets", "BTC=60,ETH=40", "--fee-pct", "0.5"],
                ["rebalance", "--values", "BTC=8000,ETH=2000",
                 "--targets", "BTC=60,ETH=40"],
            ]
            for argv in cases:
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(argv), 0, argv)
                json.loads(out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["report", tx, "--price",
                                       "BTC=250,ETH=20"]), 0)
            self.assertIn("PAPER ONLY", out.getvalue())
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["portfolio", "/nope/x.csv"]), 2)
            self.assertIn("error:", err.getvalue())

    def test_demo_on_labeled_synthetic_examples(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertTrue(
            demo["portfolio"]["coverage"]["synthetic_sample"])
        self.assertEqual(demo["portfolio"]["totals"]["market_value"],
                         22950.0)
        self.assertEqual(
            demo["portfolio"]["totals"]["realized_pnl_fifo"], 493.5)
        self.assertAlmostEqual(demo["rebalance_example"]
                               ["delta_usd_sum"], 0.0, places=2)
        md = render_markdown(demo["portfolio"])
        self.assertIn("SYNTHETIC SAMPLE DATA", md)

    def test_langchain_tools_plain_functions(self):
        from cryptoagent import langchain_tools as lt
        self.assertEqual(len(lt.TOOLS), 5)
        self.assertIn("NEVER ask for", lt.SYSTEM_PROMPT)
        self.assertIn("seed phrase", lt.SYSTEM_PROMPT)

        def call(fn, **kwargs):
            return (fn.invoke(kwargs) if hasattr(fn, "invoke")
                    else fn(**kwargs))

        path = str(ROOT / "examples" / "synthetic_transactions.csv")
        result = json.loads(call(lt.portfolio_summary, path=path,
                                 prices="BTC=65000,ETH=3200,SOL=180"))
        self.assertEqual(result["totals"]["market_value"], 22950.0)
        plan = json.loads(call(lt.plan_dca, amount=100.0, periods=12))
        self.assertFalse(plan["units"]["available"])
        rb = json.loads(call(lt.rebalance_plan, values="BTC=8000,ETH=2000",
                             targets="BTC=60,ETH=40"))
        self.assertAlmostEqual(rb["delta_usd_sum"], 0.0, places=2)


if __name__ == "__main__":
    unittest.main()
