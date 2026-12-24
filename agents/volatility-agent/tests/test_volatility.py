import io
import json
import math
import statistics
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from volatility.cli import main
from volatility.forecast import ewma_forecast
from volatility.indicators import atr, classify_percentile, implied_vs_realized, vol_regime
from volatility.ingest import IngestError, load_dataset
from volatility.langchain_tools import TOOLS, analyze_dataset
from volatility.realized import (close_to_close, garman_klass, parkinson,
                                 percentile_rank, rolling_volatility)
from volatility.report import analyze, render_markdown
from volatility.sizing import vol_target_size

ROOT = Path(__file__).resolve().parent.parent


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


# 30 bars, closes alternating up/down so returns are known; H/L = close +/-1%
def make_bars(n=30, iv=False):
    lines = ["date,open,high,low,close,volume" + (",implied_vol" if iv else "")]
    price = 100.0
    for i in range(n):
        o = price
        c = o * (1.01 if i % 2 == 0 else 0.995)
        h, l = max(o, c) * 1.01, min(o, c) * 0.99
        row = f"2026-01-{i + 1:02d},{o:.4f},{h:.4f},{l:.4f},{c:.4f},1000"
        lines.append(row + (",0.25" if iv else ""))
        price = c
    return "\n".join(lines) + "\n"


class TestIngest(unittest.TestCase):
    def test_csv_mapping_synthetic_and_sorting(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", "# SYNTHETIC SAMPLE\n" + make_bars()))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.mapping["close"], "close")
            self.assertEqual(ds.row_count, 30)
            self.assertIn("implied_vol", ds.coverage()["missing_fields"])
            self.assertEqual(ds.coverage()["invalid_ohlc_bars"], 0)

    def test_alias_headers_map_override_and_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.csv",
                         "when,last_px,hi,lo\n2026-01-01,100,101,99\n"
                         "2026-01-02,102,103,100\n2026-01-03,101,102,100\n")
            ds = load_dataset(path, map_override="date=when,close=last_px,"
                                                 "high=hi,low=lo")
            self.assertEqual(ds.rows[1]["close"], 102.0)
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="close=nope")
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="bogus=last_px")
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))


class TestRealized(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "b.csv", make_bars()))

    def tearDown(self):
        self.tmp.cleanup()

    def test_close_to_close_hand_checked(self):
        closes = [r["close"] for r in self.ds.rows]
        rets = [math.log(b / a) for a, b in zip(closes, closes[1:])]
        expected = statistics.stdev(rets) * math.sqrt(252)
        got = close_to_close(self.ds)
        self.assertTrue(got["available"])
        self.assertAlmostEqual(got["annualized_vol"], round(expected, 6),
                               places=6)
        self.assertEqual(got["observations"], 29)

    def test_parkinson_and_garman_klass_hand_checked(self):
        pk_terms = [math.log(r["high"] / r["low"]) ** 2 for r in self.ds.rows]
        expected_pk = math.sqrt(statistics.fmean(pk_terms)
                                / (4 * math.log(2)) * 252)
        self.assertAlmostEqual(parkinson(self.ds)["annualized_vol"],
                               round(expected_pk, 6), places=6)
        coef = 2 * math.log(2) - 1
        gk_terms = [0.5 * math.log(r["high"] / r["low"]) ** 2
                    - coef * math.log(r["close"] / r["open"]) ** 2
                    for r in self.ds.rows]
        expected_gk = math.sqrt(statistics.fmean(gk_terms) * 252)
        self.assertAlmostEqual(garman_klass(self.ds)["annualized_vol"],
                               round(expected_gk, 6), places=6)

    def test_missing_high_low_open_unavailable_not_invented(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "c.csv",
                                    "date,close\n2026-01-01,100\n"
                                    "2026-01-02,101\n2026-01-03,99\n"
                                    "2026-01-04,102\n"))
            self.assertTrue(close_to_close(ds)["available"])
            self.assertFalse(parkinson(ds)["available"])
            self.assertFalse(garman_klass(ds)["available"])
            self.assertFalse(atr(ds)["available"])
            self.assertIn("high", parkinson(ds)["reason"])

    def test_rolling_and_percentile_rank(self):
        self.assertEqual(percentile_rank([1, 2, 3, 4], 3), 75.0)
        roll = rolling_volatility(self.ds, window=10)
        self.assertTrue(roll["available"])
        self.assertEqual(roll["points"], 20)  # 29 returns - 10 + 1
        self.assertIsNotNone(roll["percentile_rank_of_latest"])
        short = rolling_volatility(self.ds, window=100)
        self.assertFalse(short["available"])


class TestIndicators(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "b.csv", make_bars()))

    def tearDown(self):
        self.tmp.cleanup()

    def test_regime_bands_and_classification(self):
        self.assertEqual(classify_percentile(10), "low")
        self.assertEqual(classify_percentile(35), "normal")
        self.assertEqual(classify_percentile(65), "elevated")
        self.assertEqual(classify_percentile(90), "high")
        self.assertEqual(classify_percentile(99), "extreme")
        regime = vol_regime(self.ds, window=10)
        self.assertTrue(regime["available"])
        self.assertIn(regime["regime"],
                      ("low", "normal", "elevated", "high", "extreme"))

    def test_atr_hand_checked(self):
        # Wilder ATR(3) recomputed independently.
        trs, prev = [], None
        for r in self.ds.rows:
            tr = r["high"] - r["low"] if prev is None else max(
                r["high"] - r["low"], abs(r["high"] - prev),
                abs(r["low"] - prev))
            trs.append(tr)
            prev = r["close"]
        value = statistics.fmean(trs[:3])
        for tr in trs[3:]:
            value = (value * 2 + tr) / 3
        got = atr(self.ds, period=3)
        self.assertAlmostEqual(got["atr"], round(value, 6), places=6)
        self.assertGreater(got["atr_pct_of_last_close"], 0)
        self.assertFalse(atr(self.ds, period=100)["available"])

    def test_iv_spread_supplied_column_and_missing(self):
        missing = implied_vs_realized(self.ds, window=10)
        self.assertFalse(missing["available"])
        self.assertIn("no implied vol supplied", missing["reason"])
        supplied = implied_vs_realized(self.ds, iv=0.25, window=10)
        self.assertTrue(supplied["available"])
        self.assertAlmostEqual(
            supplied["spread_iv_minus_rv"],
            round(0.25 - supplied["realized_vol"], 6), places=6)
        with tempfile.TemporaryDirectory() as t:
            ds_iv = load_dataset(write(t, "iv.csv", make_bars(iv=True)))
            from_col = implied_vs_realized(ds_iv, window=10)
            self.assertEqual(from_col["implied_vol"], 0.25)
            self.assertIn("column", from_col["implied_vol_source"])
        with self.assertRaises(ValueError):  # percent passed as decimal
            implied_vs_realized(self.ds, iv=25, window=10)


class TestForecastAndSizing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "b.csv", make_bars()))

    def tearDown(self):
        self.tmp.cleanup()

    def test_ewma_forecast_labeled_estimate(self):
        fc = ewma_forecast(self.ds, lam=0.94, horizon=5)
        self.assertTrue(fc["available"])
        self.assertTrue(fc["estimate"])
        self.assertAlmostEqual(fc["horizon_vol"],
                               round(fc["next_bar_daily_vol"]
                                     * math.sqrt(5), 6), places=5)
        with self.assertRaises(ValueError):
            ewma_forecast(self.ds, lam=1.5)

    def test_vol_target_sizing_and_cap(self):
        size = vol_target_size(self.ds, target_vol=0.10,
                               portfolio_value=10000, window=10)
        self.assertTrue(size["available"])
        self.assertTrue(size["paper_only"])
        self.assertAlmostEqual(size["paper_notional"],
                               round(size["weight"] * 10000, 2), places=2)
        capped = vol_target_size(self.ds, target_vol=2.0,
                                 portfolio_value=10000, window=10)
        self.assertTrue(capped["cap_applied"])
        self.assertEqual(capped["weight"], 1.0)  # no leverage by default
        with self.assertRaises(ValueError):
            vol_target_size(self.ds, target_vol=10, portfolio_value=10000)


class TestCliReportTools(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_commands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "b.csv", make_bars(iv=True))
            for argv in (["analyze", path], ["realized", path],
                         ["rolling", path, "--window", "10"],
                         ["regime", path, "--window", "10"],
                         ["atr", path], ["spread", path],
                         ["spread", path, "--iv-pct", "30"],
                         ["size", path, "--target-vol", "0.10",
                          "--portfolio", "10000"],
                         ["forecast", path]):
                code, out, _ = self.run_cli(argv)
                self.assertEqual(code, 0, argv)
                json.loads(out)
            code, out, _ = self.run_cli(["report", path])
            self.assertEqual(code, 0)
            self.assertIn("# Volatility report", out)
            code, _, err = self.run_cli(["analyze", str(Path(t) / "no.csv")])
            self.assertEqual(code, 2)
            self.assertIn("error:", err)
            code, _, _ = self.run_cli(
                ["size", path, "--target-vol", "10", "--portfolio", "100"])
            self.assertEqual(code, 2)

    def test_demo_synthetic_labeled_and_report(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertTrue(demo["coverage"]["synthetic_sample"])
        self.assertTrue(demo["regime"]["available"])
        ds = load_dataset(ROOT / "examples" / "synthetic_ohlcv.csv")
        md = render_markdown(analyze(ds, target_vol=0.10,
                                     portfolio_value=10000))
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertIn("paper only", md)

    def test_langchain_tools_plain_functions(self):
        self.assertEqual(len(TOOLS), 4)
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "b.csv", make_bars())
            fn = getattr(analyze_dataset, "func", analyze_dataset)
            result = json.loads(fn(path))
            self.assertIn("coverage", result)
            self.assertFalse(result["implied_vs_realized"]["available"])


if __name__ == "__main__":
    unittest.main()
