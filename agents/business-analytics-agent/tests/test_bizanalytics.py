import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bizanalytics.anomalies import detect_anomalies, detect_in_series
from bizanalytics.cli import main
from bizanalytics.forecast import forecast_metric, linear_regression
from bizanalytics.funnel import funnel
from bizanalytics.ingest import IngestError, load_dataset, parse_number
from bizanalytics.kpis import compute_kpis
from bizanalytics.report import analyze, render_markdown
from bizanalytics.segments import segment_breakdowns

ROOT = Path(__file__).resolve().parent.parent


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


SALES = """date,revenue,cost,customer_id,product,channel,quantity,marketing_spend,churned
2025-01-05,100,60,C1,Widget,online,1,10,false
2025-01-20,200,100,C2,Plan,retail,2,10,true
2025-02-05,150,75,C1,Widget,online,1,10,false
2026-01-05,300,150,C3,Plan,online,3,30,false
2026-02-05,330,165,C1,Widget,retail,1,0,false
"""


class TestIngest(unittest.TestCase):
    def test_csv_auto_mapping_and_synthetic_label(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", "# SYNTHETIC SAMPLE\n" + SALES))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.mapping["amount"], "revenue")
            self.assertEqual(ds.row_count, 5)
            self.assertIn("stage", ds.coverage()["missing_fields"])

    def test_json_records_and_alias_headers(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.json", json.dumps({"records": [
                {"Order Date": "2026-01-01", "Total Amount": "$1,200.50",
                 "Buyer ID": "B1", "Qty": 2}]}))
            ds = load_dataset(path)
            self.assertEqual(ds.rows[0]["amount"], 1200.50)
            self.assertEqual(ds.rows[0]["customer_id"], "B1")
            self.assertEqual(ds.rows[0]["quantity"], 2.0)

    def test_explicit_map_override_and_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.csv", "when,total_usd\n2026-01-01,42\n")
            ds = load_dataset(path, map_override="amount=total_usd,date=when")
            self.assertEqual(ds.rows[0]["amount"], 42.0)
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="amount=nope")
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="bogus=total_usd")
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))

    def test_money_parsing(self):
        self.assertEqual(parse_number("$1,200.50"), 1200.50)
        self.assertEqual(parse_number("(50)"), -50.0)
        self.assertIsNone(parse_number("n/a"))


class TestKpis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "s.csv", SALES))
        self.k = compute_kpis(self.ds)

    def tearDown(self):
        self.tmp.cleanup()

    def test_revenue_margin_growth(self):
        self.assertEqual(self.k["total_revenue"]["value"], 1080.0)
        self.assertAlmostEqual(self.k["gross_margin_pct"]["value"],
                               (1080 - 550) / 1080 * 100, places=2)
        # MoM: 2026-02 (330) vs 2026-01 (300) = +10%
        self.assertEqual(self.k["mom_growth_pct"]["value"], 10.0)
        # YoY: 2026-02 vs 2025-02 (150) = +120%
        self.assertEqual(self.k["yoy_growth_pct"]["value"], 120.0)

    def test_cac_ltv_churn_when_fields_present(self):
        # spend 60 / 3 first-seen customers = 20; LTV 1080/3 = 360
        self.assertEqual(self.k["cac"]["value"], 20.0)
        self.assertEqual(self.k["ltv"]["value"], 360.0)
        self.assertEqual(self.k["ltv_cac_ratio"]["value"], 18.0)
        # 1 of 3 customers churned
        self.assertAlmostEqual(self.k["churn_rate_pct"]["value"], 33.33,
                               places=2)

    def test_missing_fields_unavailable_never_invented(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "x.csv",
                                    "date,revenue\n2026-01-01,10\n"))
            k = compute_kpis(ds)
            for name in ("gross_margin_pct", "cac", "ltv", "churn_rate_pct",
                         "unique_customers", "yoy_growth_pct"):
                self.assertFalse(k[name]["available"], name)
                self.assertIsNone(k[name]["value"], name)
                self.assertTrue(k[name]["reason"], name)


class TestSegmentsAnomaliesForecastFunnel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "s.csv", SALES))

    def tearDown(self):
        self.tmp.cleanup()

    def test_segments_and_cohorts(self):
        seg = segment_breakdowns(self.ds)
        by_product = {s["segment"]: s for s in seg["product"]["segments"]}
        self.assertEqual(by_product["Widget"]["revenue"], 580.0)
        self.assertEqual(by_product["Plan"]["revenue"], 500.0)
        cohorts = {s["cohort"]: s for s in seg["cohort"]["segments"]}
        self.assertEqual(cohorts["2025-01"]["customers"], 2)
        self.assertFalse(segment_breakdowns(
            load_dataset(write(self.tmp.name, "y.csv",
                               "date,revenue\n2026-01-01,5\n")),
            by="channel")["channel"]["available"])

    def test_anomaly_outlier_both_methods_and_small_n(self):
        points = [(f"p{i}", 100.0 + i) for i in range(20)] + [("spike", 5000.0)]
        r = detect_in_series(points)
        spike = [a for a in r["anomalies"] if a["label"] == "spike"][0]
        self.assertEqual(set(spike["flagged_by"]), {"z_score", "iqr"})
        self.assertFalse(detect_in_series([("a", 1.0)])["available"])
        self.assertIn("row_level", detect_anomalies(self.ds))

    def test_forecast_regression_r2_and_estimate_label(self):
        reg = linear_regression([0, 1, 2, 3], [10, 20, 30, 40])
        self.assertEqual(reg["slope"], 10.0)
        self.assertEqual(reg["r_squared"], 1.0)
        rows = "\n".join(f"2026-{m:02d}-01,{m * 100}" for m in range(1, 7))
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "f.csv", "date,revenue\n" + rows + "\n"))
            fc = forecast_metric(ds, periods=2)
            self.assertTrue(fc["estimate"])
            self.assertEqual(fc["trend"]["r_squared"], 1.0)
            self.assertEqual(fc["forecast"][0]["month"], "2026-07")
            self.assertEqual(fc["forecast"][0]["linear_regression"], 700.0)
            self.assertTrue(all(p["estimate"] for p in fc["forecast"]))
            short = load_dataset(write(t, "g.csv",
                                       "date,revenue\n2026-01-01,5\n"))
            self.assertFalse(forecast_metric(short)["available"])

    def test_funnel_conversion_and_missing_stage(self):
        self.assertFalse(funnel(self.ds)["available"])  # sales has no stage
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "fn.csv",
                                    "customer_id,stage\n"
                                    "A,visit\nB,visit\nC,visit\nD,visit\n"
                                    "A,signup\nB,signup\nA,purchase\n"))
            fn = funnel(ds)
            counts = {s["stage"]: s["count"] for s in fn["stages"]}
            self.assertEqual(counts, {"visit": 4, "signup": 2, "purchase": 1})
            self.assertEqual(fn["overall_conversion_pct"], 25.0)


class TestReportCliDemo(unittest.TestCase):
    def test_report_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "s.csv", SALES))
            md = render_markdown(analyze(ds))
            self.assertIn("## KPIs", md)
            self.assertIn("Forecast (estimate)", md)
            self.assertIn("Unavailable", md)  # funnel: no stage column
            json.dumps(analyze(ds), default=str)  # serializable

    def test_cli_subcommands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "s.csv", SALES)
            for cmd in ("analyze", "kpis", "segments", "anomalies",
                        "forecast", "funnel"):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main([cmd, path]), 0, cmd)
                json.loads(out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["report", path]), 0)
            self.assertIn("# Business analytics report", out.getvalue())
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["kpis", "/nope/missing.csv"]), 2)
            self.assertIn("error:", err.getvalue())

    def test_demo_on_labeled_synthetic_examples(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertTrue(demo["coverage"]["synthetic_sample"])
        self.assertGreater(demo["headline_kpis"]["total_revenue"]["value"], 0)
        self.assertEqual(demo["funnel_example"]["overall_conversion_pct"], 19.0)
        # deliberate outlier month flagged on monthly totals
        labels = [a["label"] for a in
                  demo["anomalies"]["monthly_totals"]["anomalies"]]
        self.assertIn("2026-03", labels)

    def test_langchain_tools_plain_functions(self):
        from bizanalytics import langchain_tools as lt
        self.assertEqual(len(lt.TOOLS), 4)
        self.assertIn("unavailable", lt.SYSTEM_PROMPT)
        # Works whether wrapped by @tool or plain: invoke accordingly.
        fn = lt.kpi_summary
        path = str(ROOT / "examples" / "synthetic_sales.csv")
        result = fn.invoke({"path": path}) if hasattr(fn, "invoke") \
            else fn(path)
        self.assertGreater(json.loads(result)["total_revenue"]["value"], 0)


if __name__ == "__main__":
    unittest.main()
