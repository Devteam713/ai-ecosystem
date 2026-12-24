import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backtesting.analysis import parameter_sweep, walk_forward
from backtesting.cli import main
from backtesting.engine import buy_and_hold, run_backtest
from backtesting.indicators import ema, rsi, sma
from backtesting.ingest import Bar, IngestError, load_dataset
from backtesting.langchain_tools import SYSTEM_PROMPT, TOOLS, run_backtest as tool_run
from backtesting.metrics import compute_metrics
from backtesting.report import full_backtest, render_markdown
from backtesting.strategies import StrategyError, make_signals

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "synthetic_ohlcv.csv"


def bars_from_closes(closes, opens=None, volumes=None):
    start = date(2026, 1, 1)
    bars = []
    for i, close in enumerate(closes):
        open_ = opens[i] if opens else close
        bars.append(Bar(start + timedelta(days=i), open_,
                        max(open_, close), min(open_, close), close,
                        volumes[i] if volumes else None))
    return bars


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


OHLCV = """date,open,high,low,close,volume
2026-01-01,10,11,9,10.5,1000
2026-01-02,10.5,12,10,11.5,1200
2026-01-03,11.5,12,11,11,900
"""


class TestIngest(unittest.TestCase):
    def test_csv_synthetic_label_and_coverage(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", "# SYNTHETIC SAMPLE\n"
                                    + OHLCV))
            self.assertTrue(ds.synthetic)
            cov = ds.coverage()
            self.assertEqual(cov["bars_loaded"], 3)
            self.assertEqual(cov["missing_fields"], [])
            self.assertIn("SYNTHETIC", cov["data_label"])

    def test_aliases_missing_volume_and_skipped_rows(self):
        text = ("Timestamp,O,H,L,Last Price\n"
                "2026-01-01,10,11,9,10.5\n"
                "2026-01-01,10,11,9,10.5\n"      # duplicate date
                "2026-01-02,10,,9,10.5\n"         # missing high
                "not-a-date,10,11,9,10.5\n")
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.csv", text)
            ds = load_dataset(path, map_override="close=Last Price")
            self.assertEqual(ds.row_count, 1)
            self.assertEqual(ds.skipped["duplicate_date"], 1)
            self.assertEqual(ds.skipped["missing_ohlc_value"], 1)
            self.assertEqual(ds.skipped["unparseable_date"], 1)
            self.assertIn("volume", ds.coverage()["missing_fields"])
            self.assertTrue(any("volume" in w
                                for w in ds.coverage()["warnings"]))

    def test_missing_required_and_bad_map_are_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.csv", "date,open\n2026-01-01,10\n")
            with self.assertRaises(IngestError):
                load_dataset(path)
            path = write(t, "b.csv", OHLCV)
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="close=nope")
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="bogus=close")
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))


class TestIndicators(unittest.TestCase):
    def test_sma_ema_warmup_is_none(self):
        self.assertEqual(sma([1, 2, 3, 4], 2), [None, 1.5, 2.5, 3.5])
        e = ema([1, 2, 3, 4, 5], 3)
        self.assertEqual(e[:2], [None, None])
        self.assertAlmostEqual(e[2], 2.0)

    def test_rsi_extremes(self):
        up = rsi([float(i) for i in range(1, 30)], 14)
        down = rsi([float(i) for i in range(30, 1, -1)], 14)
        self.assertEqual(up[-1], 100.0)
        self.assertEqual(down[-1], 0.0)
        self.assertTrue(all(v is None for v in up[:14]))


class TestEngine(unittest.TestCase):
    def test_next_open_execution_no_lookahead(self):
        # Signal at bar 0 close must buy at bar 1 open (11), not bar 0.
        bars = bars_from_closes([10, 10, 20, 20], opens=[10, 11, 12, 13])
        result = run_backtest(bars, [1, 1, 0, 0], initial_cash=1100,
                              fee_bps=0, slippage_bps=0)
        self.assertEqual(len(result.trades), 1)
        trade = result.trades[0]
        self.assertEqual(trade.entry_price, 11)
        self.assertEqual(trade.exit_price, 13)  # signal[2]=0 -> bar 3 open
        self.assertAlmostEqual(trade.pnl, 200.0)
        self.assertAlmostEqual(result.final_equity, 1300.0)
        self.assertEqual([p["equity"] for p in result.equity_curve],
                         [1100, 1000, 2000, 1300])

    def test_fees_and_slippage_reduce_equity(self):
        bars = bars_from_closes([10, 10, 20, 20], opens=[10, 11, 12, 13])
        free = run_backtest(bars, [1, 1, 0, 0], initial_cash=1100,
                            fee_bps=0, slippage_bps=0)
        costly = run_backtest(bars, [1, 1, 0, 0], initial_cash=1100,
                              fee_bps=100, slippage_bps=100)
        self.assertLess(costly.final_equity, free.final_equity)
        self.assertGreater(costly.total_fees, 0)
        self.assertAlmostEqual(costly.trades[0].entry_price, 11 * 1.01)

    def test_close_at_end_flagged_and_benchmark(self):
        bars = bars_from_closes([10, 12, 15])
        result = run_backtest(bars, [1, 1, 1], initial_cash=1000,
                              fee_bps=0, slippage_bps=0)
        self.assertEqual(result.trades[0].exit_reason, "end_of_data")
        bench = buy_and_hold(bars, 1000, fee_bps=0, slippage_bps=0)
        self.assertAlmostEqual(bench["total_return_pct"], 50.0)

    def test_invalid_engine_inputs(self):
        bars = bars_from_closes([10, 11])
        with self.assertRaises(ValueError):
            run_backtest(bars, [1], )
        with self.assertRaises(ValueError):
            run_backtest(bars, [1, 2])
        with self.assertRaises(ValueError):
            run_backtest(bars, [1, 1], position_fraction=2.0)


class TestMetrics(unittest.TestCase):
    def test_drawdown_hand_checked(self):
        bars = bars_from_closes([100, 120, 60, 90])
        result = run_backtest(bars, [1, 1, 1, 1], initial_cash=10000,
                              fee_bps=0, slippage_bps=0, initial_signal=1)
        m = compute_metrics(result)
        self.assertAlmostEqual(m["max_drawdown_pct"]["value"], -50.0)
        self.assertEqual(m["max_drawdown_pct"]["trough_date"],
                         bars[2].date.isoformat())
        self.assertTrue(m["sharpe_ratio"]["available"])
        self.assertTrue(m["sortino_ratio"]["available"])

    def test_no_trades_metrics_unavailable_not_invented(self):
        bars = bars_from_closes([10, 11, 12, 13])
        result = run_backtest(bars, [0, 0, 0, 0], fee_bps=0,
                              slippage_bps=0)
        m = compute_metrics(result)
        self.assertEqual(m["total_return_pct"]["value"], 0.0)
        for key in ("win_rate_pct", "profit_factor", "sharpe_ratio"):
            self.assertFalse(m[key]["available"], key)
            self.assertIsNone(m[key]["value"])
            self.assertIn("reason", m[key])

    def test_profit_factor_unavailable_without_losses(self):
        bars = bars_from_closes([10, 11, 12, 13])
        result = run_backtest(bars, [1, 1, 1, 1], fee_bps=0,
                              slippage_bps=0, initial_signal=1)
        m = compute_metrics(result)
        self.assertEqual(m["win_rate_pct"]["value"], 100.0)
        self.assertFalse(m["profit_factor"]["available"])
        self.assertIn("unbounded", m["profit_factor"]["reason"])


class TestStrategies(unittest.TestCase):
    def test_builtins_produce_signals(self):
        closes = [100 - i for i in range(20)] + [80 + 2 * i
                                                 for i in range(30)]
        bars = bars_from_closes([float(c) for c in closes])
        signals, params = make_signals(bars, "sma_crossover",
                                       {"fast": 5, "slow": 15})
        self.assertEqual(signals[-1], 1)
        self.assertEqual(params, {"fast": 5, "slow": 15})
        signals, _ = make_signals(bars, "breakout",
                                  {"lookback": 10, "exit_lookback": 5})
        self.assertIn(1, signals)
        dip = bars_from_closes([100.0 - 2 * i for i in range(20)]
                               + [62.0 + 3 * i for i in range(20)])
        signals, _ = make_signals(dip, "rsi_mean_reversion", {})
        self.assertIn(1, signals)

    def test_bad_params_are_errors(self):
        bars = bars_from_closes([float(i) for i in range(10, 60)])
        with self.assertRaises(StrategyError):
            make_signals(bars, "sma_crossover", {"fast": 30, "slow": 10})
        with self.assertRaises(StrategyError):
            make_signals(bars, "sma_crossover", {"fastt": 5})
        with self.assertRaises(StrategyError):
            make_signals(bars, "nope", {})

    def test_custom_rule_and_its_errors(self):
        closes = [60.0 - i for i in range(25)] + [36.0 + 2 * i
                                                  for i in range(35)]
        bars = bars_from_closes(closes, volumes=[1000.0] * 60)
        rule = {"name": "t",
                "entry": {"all": [{"indicator": "close",
                                   "op": "crosses_above",
                                   "compare": {"indicator": "sma",
                                               "period": 10}}]},
                "exit": {"any": [{"indicator": "rsi", "period": 14,
                                  "op": ">", "value": 95}]}}
        signals, resolved = make_signals(bars, "custom", rule=rule)
        self.assertIn(1, signals)
        self.assertEqual(resolved["name"], "t")
        bad = dict(rule, entry={"all": [{"indicator": "close",
                                         "op": "moon", "value": 1}]})
        with self.assertRaises(StrategyError):
            make_signals(bars, "custom", rule=bad)
        vol_rule = {"entry": {"all": [{"indicator": "volume", "op": ">",
                                       "value": 1}]},
                    "exit": {"any": [{"indicator": "close", "op": "<",
                                      "value": 1}]}}
        no_vol = bars_from_closes([float(i) for i in range(10, 70)])
        with self.assertRaises(StrategyError):  # volume unavailable
            make_signals(no_vol, "custom", rule=vol_rule)


class TestAnalysis(unittest.TestCase):
    def setUp(self):
        self.ds = load_dataset(EXAMPLE)

    def test_walk_forward_fixed_and_grid(self):
        out = walk_forward(self.ds.bars, "sma_crossover",
                           {"fast": 10, "slow": 30}, folds=4)
        self.assertEqual(len(out["fold_results"]), 4)
        self.assertIn("compounded_test_return_pct",
                      out["out_of_sample_summary"])
        grid_out = walk_forward(
            self.ds.bars, "sma_crossover", folds=3,
            grid={"fast": [5, 10], "slow": [30, 50]})
        for fold in grid_out["fold_results"]:
            self.assertIn(fold["chosen_params"]["fast"], (5, 10))
            self.assertLess(fold["train_range"][1],
                            fold["test_range"][0])
        with self.assertRaises(StrategyError):
            walk_forward(self.ds.bars[:20], "sma_crossover", folds=4)

    def test_sweep_ranked_with_overfit_warning(self):
        out = parameter_sweep(self.ds.bars, "sma_crossover",
                              {"fast": [5, 10, 40], "slow": [30, 50]},
                              train_ratio=0.7)
        # fast=40 >= slow=30 is invalid and counted as skipped.
        self.assertEqual(out["combinations_skipped_invalid"], 1)
        self.assertEqual(out["combinations_tried"], 5)
        self.assertTrue(out["overfit_warnings"])
        best = out["results_ranked_by_in_sample"][0]
        self.assertIn("in_sample", best)
        self.assertIn("out_of_sample", best)
        with self.assertRaises(StrategyError):  # grid cap
            parameter_sweep(self.ds.bars, "sma_crossover",
                            {"fast": list(range(1, 40)),
                             "slow": list(range(40, 80))})


class TestCliAndTools(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_demo_on_synthetic(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["coverage"]["bars_loaded"], 504)
        for name in ("sma_crossover", "rsi_mean_reversion", "breakout",
                     "custom"):
            self.assertIn(name, demo["strategies"])
        self.assertTrue(demo["sweep_example"]["overfit_warnings"])

    def test_backtest_report_sweep_walkforward_cli(self):
        code, out, _ = self.run_cli(
            ["backtest", str(EXAMPLE), "--strategy", "breakout",
             "--params", "lookback=20,exit_lookback=10",
             "--no-equity-curve"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertIn("trade_log", report)
        self.assertIn("Not financial advice", report["disclaimer"])

        code, out, _ = self.run_cli(["report", str(EXAMPLE)])
        self.assertEqual(code, 0)
        self.assertIn("SYNTHETIC", out)
        self.assertIn("Trade log", out)

        code, out, _ = self.run_cli(
            ["sweep", str(EXAMPLE), "--param", "fast=5,10",
             "--param", "slow=30,50"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["combinations_tried"], 4)

        code, out, _ = self.run_cli(
            ["walkforward", str(EXAMPLE), "--folds", "3",
             "--param", "fast=5,10", "--param", "slow=30,50"])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["fold_results"]), 3)

        code, out, _ = self.run_cli(["strategies"])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["strategies"]), 4)

    def test_cli_errors_exit_2(self):
        code, _, err = self.run_cli(["backtest", "/nonexistent.csv"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        code, _, err = self.run_cli(
            ["backtest", str(EXAMPLE), "--strategy", "custom"])
        self.assertEqual(code, 2)
        self.assertIn("--rule", err)
        code, _, _ = self.run_cli(["sweep", str(EXAMPLE)])
        self.assertEqual(code, 2)

    def test_custom_rule_cli_and_markdown(self):
        code, out, _ = self.run_cli(
            ["backtest", str(EXAMPLE), "--strategy", "custom",
             "--rule", str(ROOT / "examples" / "custom_rule.json"),
             "--no-equity-curve"])
        self.assertEqual(code, 0)
        self.assertGreater(len(json.loads(out)["trade_log"]), 0)
        ds = load_dataset(EXAMPLE)
        md = render_markdown(full_backtest(ds, include_equity_curve=False))
        self.assertIn("SYNTHETIC", md)
        self.assertIn("Buy-and-hold", md)

    def test_langchain_tools_plain_functions(self):
        self.assertEqual(len(TOOLS), 4)
        self.assertIn("Never promise profit", SYSTEM_PROMPT)
        out = json.loads(tool_run(str(EXAMPLE), "sma_crossover",
                                  '{"fast": 10, "slow": 30}'))
        self.assertTrue(out["coverage"]["synthetic_sample"])
        self.assertIn("metrics", out)


if __name__ == "__main__":
    unittest.main()
