import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from broker.bestexec import best_execution
from broker.cli import main
from broker.ingest import load_dataset, parse_number
from broker.langchain_tools import TOOLS, broker_scorecard
from broker.reconcile import reconcile
from broker.routing import load_ticks, simulate_order
from broker.scorecard import parse_weights, scorecard

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"


def tmp(content, suffix=".csv"):
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False)
    f.write(content)
    f.close()
    return f.name


TICKS = ("timestamp,price\n"
         "t0,100.00\nt1,99.80\nt2,99.40\nt3,98.90\nt4,98.40\nt5,99.60\n")


class TestScorecard(unittest.TestCase):
    def test_ranking_hand_checked(self):
        # Beta: 0*.25+100*(.25+.15+.15+.20)=75; Alpha: 25+12.5+15+0+10=62.5
        # Gamma: commission (4.95-1)/4.95*100=79.8, rest 0, /0.85 -> 23.47
        r = scorecard(load_dataset(EX / "synthetic_brokers.csv"))
        self.assertEqual([x["broker"] for x in r["ranking"]],
                         ["Beta Example", "Alpha Example", "Gamma Example"])
        self.assertEqual([x["total_score"] for x in r["ranking"]],
                         [75.0, 62.5, 23.47])
        self.assertTrue(r["coverage"]["synthetic_sample"])

    def test_missing_criterion_unavailable_and_renormalized(self):
        r = scorecard(load_dataset(EX / "synthetic_brokers.csv"))
        gamma = r["ranking"][2]
        self.assertEqual(gamma["missing_criteria"], ["margin_rate"])
        self.assertEqual(gamma["weight_coverage"], 0.85)
        self.assertFalse(gamma["criteria"]["margin_rate"]["available"])
        self.assertIsNone(gamma["criteria"]["margin_rate"]["value"])

    def test_custom_weights_flip_ranking(self):
        w = "commission=1,spread=0,account_fee=0,margin_rate=0,platform=0"
        r = scorecard(load_dataset(EX / "synthetic_brokers.csv"), w)
        self.assertEqual(r["ranking"][0]["broker"], "Alpha Example")
        self.assertEqual(r["ranking"][0]["total_score"], 100.0)
        with self.assertRaises(ValueError):
            parse_weights("bogus=1")

    def test_no_fields_unavailable_not_invented(self):
        path = tmp("broker,commission_per_trade\nEmpty Co,\nFull Co,1\n")
        r = scorecard(load_dataset(path))
        empty = [x for x in r["ranking"] if x["broker"] == "Empty Co"][0]
        self.assertIsNone(empty["total_score"])
        self.assertIsNone(empty["rank"])


class TestRouting(unittest.TestCase):
    def setUp(self):
        self.ticks = load_ticks(load_dataset(tmp(TICKS)))

    def test_market_slippage_math(self):
        o = simulate_order(self.ticks, "buy", 100, "market", slippage_bps=10)
        self.assertEqual(o["avg_fill_price"], 100.10)  # 100 * 1.001
        self.assertEqual(o["slippage_vs_arrival_bps"], 10.0)
        self.assertEqual(o["status"], "filled")

    def test_limit_fill_and_no_fill(self):
        o = simulate_order(self.ticks, "buy", 100, "limit", limit_price=99.50)
        self.assertEqual(o["fills"][0]["tick_index"], 2)  # first tick <= 99.50
        self.assertEqual(o["avg_fill_price"], 99.40)
        o = simulate_order(self.ticks, "buy", 100, "limit", limit_price=98.00)
        self.assertEqual((o["status"], o["filled_qty"]), ("unfilled", 0.0))

    def test_limit_never_worse_than_limit_despite_slippage(self):
        # tick 99.40 + 100bps = 100.394, capped at limit 99.45
        o = simulate_order(self.ticks, "buy", 100, "limit",
                           limit_price=99.45, slippage_bps=100)
        self.assertEqual(o["avg_fill_price"], 99.45)

    def test_stop_trigger_and_no_trigger(self):
        o = simulate_order(self.ticks, "sell", 100, "stop", stop_price=98.50)
        self.assertTrue(o["triggered"])
        self.assertEqual(o["trigger_tick_index"], 4)  # 98.40 first <= 98.50
        self.assertEqual(o["avg_fill_price"], 98.40)
        o = simulate_order(self.ticks, "buy", 100, "stop", stop_price=101.0)
        self.assertEqual((o["triggered"], o["status"]), (False, "unfilled"))

    def test_partial_fill_per_tick_cap(self):
        # 30@100 + 30@99.8 + 30@99.4 + 10@98.9 = 9965/100 = 99.65
        o = simulate_order(self.ticks, "buy", 100, "market",
                           max_fill_per_tick=30)
        self.assertEqual([f["qty"] for f in o["fills"]], [30, 30, 30, 10])
        self.assertEqual(o["avg_fill_price"], 99.65)
        o = simulate_order(self.ticks, "buy", 1000, "market",
                           max_fill_per_tick=30)
        self.assertEqual(o["status"], "partial")
        self.assertEqual(o["fill_rate_pct"], 18.0)  # 6 ticks x 30 = 180 of 1000

    def test_partial_fill_volume_cap(self):
        ticks = load_ticks(load_dataset(tmp(
            "timestamp,price,volume\nt0,100,40\nt1,101,40\n")))
        o = simulate_order(ticks, "buy", 100, "market")
        self.assertEqual((o["status"], o["filled_qty"]), ("partial", 80.0))
        self.assertEqual(o["avg_fill_price"], 100.5)


class TestReconcile(unittest.TestCase):
    def test_discrepancies_hand_checked(self):
        r = reconcile(load_dataset(EX / "synthetic_statement.csv"))
        self.assertEqual(r["rows_compared"], 4)
        self.assertEqual(r["rows_unavailable"], 1)  # mystery line, not flagged
        self.assertEqual(r["discrepancies"], 2)
        self.assertEqual((r["total_expected"], r["total_charged"],
                          r["total_difference"]), (10.9, 22.9, 12.0))
        self.assertEqual(r["flagged"][0]["difference"], 10.0)

    def test_qty_times_rate_and_tolerance(self):
        path = tmp("description,charged_fee,quantity,fee_per_unit\n"
                   "per-share,1.005,100,0.01\n")  # expected 1.00, diff .005
        r = reconcile(load_dataset(path), tolerance=0.01)
        self.assertEqual(r["discrepancies"], 0)
        self.assertEqual(r["rows"][0]["expected_basis"],
                         "quantity x fee_per_unit")


class TestBestExec(unittest.TestCase):
    def test_stats_hand_checked(self):
        # bps: +5 (100), +4 sell (80), -5 (200) -> weighted -180/380=-0.4737
        # cost: 5 + 1.6 - 2 = 4.6 ; fill 380/450 = 84.4444%
        r = best_execution(load_dataset(EX / "synthetic_fills.csv"))["overall"]
        self.assertEqual(r["fill_rate_pct"], 84.4444)
        self.assertEqual(r["slippage"]["qty_weighted_avg_bps"], -0.4737)
        self.assertEqual(r["slippage"]["total_slippage_cost"], 4.6)
        self.assertEqual(r["slippage"]["pct_price_improved"], 33.3333)
        self.assertEqual(r["latency_ms"]["mean"], 177.5)
        self.assertEqual(r["latency_ms"]["median"], 160.0)
        self.assertEqual(r["latency_ms"]["p95"], 300.0)

    def test_latency_unavailable_when_not_supplied(self):
        path = tmp("side,quantity,filled_qty,arrival_price,fill_price\n"
                   "buy,10,10,100,100.10\n")
        r = best_execution(load_dataset(path))["overall"]
        self.assertFalse(r["latency_ms"]["available"])
        self.assertEqual(r["slippage"]["qty_weighted_avg_bps"], 10.0)


class TestCliAndTools(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_all_subcommands_and_demo(self):
        for argv in (["demo"],
                     ["scorecard", str(EX / "synthetic_brokers.csv")],
                     ["simulate", str(EX / "synthetic_ticks.csv"),
                      "--type", "limit", "--limit-price", "99.5",
                      "--slippage-bps", "5"],
                     ["reconcile", str(EX / "synthetic_statement.csv")],
                     ["bestexec", str(EX / "synthetic_fills.csv")]):
            code, out, _ = self.run_cli(argv)
            self.assertEqual(code, 0, argv)
            self.assertTrue(json.loads(out)["paper_only"])
        code, out, _ = self.run_cli(["demo"])
        self.assertIn("SYNTHETIC", json.loads(out)["data_label"])

    def test_input_error_exit_2(self):
        code, _, err = self.run_cli(["scorecard", "/nonexistent.csv"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        code, _, err = self.run_cli(
            ["simulate", str(EX / "synthetic_ticks.csv"), "--type", "limit"])
        self.assertEqual(code, 2)  # limit without limit price

    def test_simulate_json_feeds_bestexec(self):
        code, out, _ = self.run_cli(
            ["simulate", str(EX / "synthetic_ticks.csv"),
             "--slippage-bps", "5"])
        path = tmp(out, suffix=".json")
        r = best_execution(load_dataset(path))["overall"]
        self.assertEqual(r["slippage"]["qty_weighted_avg_bps"], 5.0)
        self.assertEqual(r["fill_rate_pct"], 100.0)

    def test_json_ingest_and_money_parsing(self):
        path = tmp(json.dumps([{"broker": "J Co", "commission": "$4.95",
                                "spread_bps": 3}]), suffix=".json")
        r = scorecard(load_dataset(path))
        self.assertEqual(r["ranking"][0]["criteria"]["commission"]["value"],
                         4.95)
        self.assertEqual(parse_number("(50)"), -50.0)
        self.assertIsNone(parse_number("n/a"))

    def test_langchain_tools_plain_functions(self):
        self.assertEqual(len(TOOLS), 4)
        fn = broker_scorecard
        result = fn.invoke({"path": str(EX / "synthetic_brokers.csv")}) \
            if hasattr(fn, "invoke") else fn(str(EX / "synthetic_brokers.csv"))
        self.assertEqual(json.loads(result)["ranking"][0]["broker"],
                         "Beta Example")


if __name__ == "__main__":
    unittest.main()
