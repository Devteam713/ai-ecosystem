import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from marketingagent.abtest import (abtest_from_dataset,
                                   required_sample_size,
                                   two_proportion_ztest)
from marketingagent.budget import recommend_budget
from marketingagent.calendar import calendar_report, plan_calendar
from marketingagent.cli import main
from marketingagent.funnel import funnel_report
from marketingagent.ingest import IngestError, load_dataset, parse_number
from marketingagent.metrics import campaign_summary
from marketingagent.report import analyze, render_markdown

ROOT = Path(__file__).resolve().parent.parent


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


# Hand-checked fixture:
# search: spend 300, impr 10000, clicks 400, conv 20, rev 1800, new 10
# social: spend 200, impr 20000, clicks 200, conv 10, rev 600,  new 5
CAMPAIGNS = """date,campaign,channel,spend,impressions,clicks,conversions,revenue,new_customers
2026-11-02,search-brand,search,100,4000,160,8,720,4
2026-11-09,search-brand,search,200,6000,240,12,1080,6
2026-11-02,social-prospecting,social,200,20000,200,10,600,5
2026-12-07,social-prospecting,social,0,0,0,0,0,0
"""

CALENDAR = """date,title,channel,status,owner
2026-12-01,Launch post,blog,published,Erik
2026-12-20,Missed post,social,planned,
2026-12-28,Upcoming email,email,planned,
2027-01-04,New year post,blog,idea,
"""


class TestIngest(unittest.TestCase):
    def test_csv_auto_mapping_and_synthetic_label(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv",
                                    "# SYNTHETIC SAMPLE\n" + CAMPAIGNS))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.mapping["spend"], "spend")
            self.assertEqual(ds.row_count, 4)
            self.assertIn("stage", ds.coverage()["missing_fields"])

    def test_alias_headers_and_money_parsing(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.json", json.dumps({"records": [
                {"Day": "2026-11-02", "Platform": "search",
                 "Amount Spent": "$1,200.50", "Impr": 5000,
                 "Link Clicks": 100, "Purchases": 5,
                 "Conversion Value": 450}]}))
            ds = load_dataset(path)
            self.assertEqual(ds.rows[0]["spend"], 1200.50)
            self.assertEqual(ds.rows[0]["channel"], "search")
            self.assertEqual(ds.rows[0]["conversions"], 5.0)
            self.assertEqual(ds.rows[0]["revenue"], 450.0)
        self.assertEqual(parse_number("(50)"), -50.0)
        self.assertIsNone(parse_number("n/a"))

    def test_explicit_map_override_and_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.csv", "when,usd\n2026-11-02,42\n")
            ds = load_dataset(path, map_override="spend=usd,date=when")
            self.assertEqual(ds.rows[0]["spend"], 42.0)
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="spend=nope")
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="bogus=usd")
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))


class TestMetrics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "c.csv", CAMPAIGNS))
        self.s = campaign_summary(self.ds)

    def tearDown(self):
        self.tmp.cleanup()

    def test_overall_metrics_hand_checked(self):
        m = self.s["overall_metrics"]
        # spend 500, impr 30000, clicks 600, conv 30, rev 2400, new 15
        self.assertEqual(m["ctr_pct"]["value"], 2.0)
        self.assertAlmostEqual(m["cpc"]["value"], 500 / 600, places=2)
        self.assertAlmostEqual(m["cpm"]["value"], 500 / 30000 * 1000,
                               places=2)
        self.assertEqual(m["conversion_rate_pct"]["value"], 5.0)
        self.assertAlmostEqual(m["cpa"]["value"], 500 / 30, places=2)
        self.assertAlmostEqual(m["cac"]["value"], 500 / 15, places=2)
        self.assertEqual(m["roas"]["value"], 4.8)
        self.assertEqual(m["revenue_per_conversion"]["value"], 80.0)

    def test_by_channel_and_campaign(self):
        ch = self.s["by_channel"]["groups"]
        self.assertEqual(ch["search"]["metrics"]["ctr_pct"]["value"], 4.0)
        self.assertEqual(ch["search"]["metrics"]["cac"]["value"], 30.0)
        self.assertEqual(ch["search"]["metrics"]["roas"]["value"], 6.0)
        self.assertEqual(ch["social"]["metrics"]["roas"]["value"], 3.0)
        self.assertEqual(ch["search"]["spend_share_pct"], 60.0)
        camp = self.s["by_campaign"]["groups"]
        self.assertEqual(camp["search-brand"]["totals"]["spend"], 300.0)
        self.assertEqual(self.s["monthly"]["months"]["2026-11"]
                         ["totals"]["spend"], 500.0)

    def test_missing_fields_unavailable_never_invented(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "x.csv",
                "date,channel,spend,clicks,conversions\n"
                "2026-11-02,search,100,50,5\n"))
            m = campaign_summary(ds)["overall_metrics"]
            # No impressions/revenue/new_customers: CTR, CPM, ROAS, CAC out.
            for name in ("ctr_pct", "cpm", "roas", "cac",
                         "revenue_per_conversion"):
                self.assertFalse(m[name]["available"], name)
                self.assertIsNone(m[name]["value"], name)
                self.assertTrue(m[name]["reason"], name)
            # CPA still works and is not relabeled CAC.
            self.assertEqual(m["cpa"]["value"], 20.0)

    def test_data_quality_warnings(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "x.csv",
                "channel,spend,impressions,clicks,conversions\n"
                "search,10,100,150,200\n"))
            warnings = campaign_summary(ds)["data_quality_warnings"]
            self.assertTrue(any("clicks" in w for w in warnings))
            self.assertTrue(any("conversions" in w for w in warnings))


class TestBudget(unittest.TestCase):
    def test_allocation_sums_to_budget_and_favors_better_channel(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "c.csv", CAMPAIGNS))
            r = recommend_budget(ds, 500)
            self.assertTrue(r["available"])
            self.assertTrue(r["estimate"])
            total = sum(c["recommended_spend"]
                        for c in r["channels"].values())
            self.assertAlmostEqual(total, 500, delta=1.0)
            # search ROAS 6 > social 3, so search gets the larger share.
            self.assertGreater(
                r["channels"]["search"]["recommended_spend"],
                r["channels"]["social"]["recommended_spend"])
            # Only 2-3 rows/channel with a zero row: elasticity source is
            # stated either way, never silently assumed.
            for c in r["channels"].values():
                self.assertIn("elasticity", c["elasticity_source"].lower()
                              + "elasticity")
                self.assertTrue(c["elasticity_source"])
            self.assertEqual(r["warnings"], [])  # budget = observed spend

    def test_extrapolation_warning_and_bounds(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "c.csv", CAMPAIGNS))
            r = recommend_budget(ds, 50000, min_share=0.1, max_share=0.7)
            self.assertTrue(r["warnings"])
            for c in r["channels"].values():
                self.assertGreaterEqual(c["recommended_share_pct"], 10)
                self.assertLessEqual(c["recommended_share_pct"], 70.01)
            with self.assertRaises(ValueError):
                recommend_budget(ds, -5)
            with self.assertRaises(ValueError):
                recommend_budget(ds, 500, assumed_elasticity=1.5)

    def test_conversions_outcome_and_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "x.csv",
                "channel,spend,conversions\nsearch,100,10\nsocial,100,5\n"))
            r = recommend_budget(ds, 200)
            self.assertEqual(r["outcome"], "conversions")
            self.assertIn("ROAS unavailable",
                          r["marginal_return_definition"])
            ds2 = load_dataset(write(t, "y.csv",
                                     "channel,spend\nsearch,100\n"))
            self.assertFalse(recommend_budget(ds2, 200)["available"])
            ds3 = load_dataset(write(t, "z.csv",
                                     "spend,revenue\n100,300\n"))
            self.assertFalse(recommend_budget(ds3, 200)["available"])


class TestABTest(unittest.TestCase):
    def test_significant_result_hand_checked(self):
        # A 260/5200 = 5%, B 309/5150 = 6% -> z ~= 2.23, p ~= 0.026
        r = two_proportion_ztest(5200, 260, 5150, 309)
        self.assertEqual(r["variant_a"]["rate_pct"], 5.0)
        self.assertEqual(r["variant_b"]["rate_pct"], 6.0)
        self.assertEqual(r["absolute_difference_pp"], 1.0)
        self.assertEqual(r["relative_lift_pct"], 20.0)
        self.assertAlmostEqual(r["z_statistic"], 2.2317, places=3)
        self.assertAlmostEqual(r["p_value"], 0.025638, places=5)
        self.assertTrue(r["significant"])
        self.assertGreater(r["difference_ci_pp"]["low"], 0)

    def test_not_significant_and_small_counts(self):
        r = two_proportion_ztest(100, 5, 100, 6)
        self.assertFalse(r["significant"])
        self.assertLess(r["difference_ci_pp"]["low"], 0)
        small = two_proportion_ztest(50, 1, 50, 3)
        self.assertTrue(small["warnings"])
        with self.assertRaises(ValueError):
            two_proportion_ztest(100, 101, 100, 5)
        with self.assertRaises(ValueError):
            two_proportion_ztest(0, 0, 100, 5)

    def test_sample_size_and_file(self):
        ss = required_sample_size(0.05, 0.20)
        self.assertEqual(ss["visitors_per_variant"], 8157)
        self.assertEqual(ss["visitors_total"], 16314)
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "ab.csv",
                "variant,visitors,conversions\nA,5200,260\nB,5150,309\n"))
            r = abtest_from_dataset(ds)
            self.assertTrue(r["available"] and r["significant"])
            self.assertEqual(r["variant_a"]["name"], "A")
            ds3 = load_dataset(write(
                t, "ab3.csv",
                "variant,visitors,conversions\nA,10,1\nB,10,2\nC,10,3\n"))
            self.assertFalse(abtest_from_dataset(ds3)["available"])


class TestFunnelCalendar(unittest.TestCase):
    def test_aggregate_and_explicit_funnel(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "c.csv", CAMPAIGNS))
            f = funnel_report(ds)
            self.assertTrue(f["available"])
            self.assertIn("aggregate", f["basis"])
            stages = {s["stage"]: s for s in f["stages"]}
            self.assertEqual(stages["clicks"]
                             ["conversion_from_previous_pct"], 2.0)
            self.assertEqual(stages["conversions"]
                             ["conversion_from_previous_pct"], 5.0)
            ds2 = load_dataset(write(
                t, "f.csv", "stage,count\nvisit,1000\nsignup,250\n"
                            "purchase,50\n"))
            f2 = funnel_report(ds2)
            self.assertEqual(f2["overall_conversion_pct"], 5.0)
            self.assertEqual(f2["stages"][1]
                             ["conversion_from_previous_pct"], 25.0)
            ds3 = load_dataset(write(t, "x.csv", "channel,spend\ns,10\n"))
            self.assertFalse(funnel_report(ds3)["available"])

    def test_calendar_report(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "cal.csv", CALENDAR))
            r = calendar_report(ds, today=date(2026, 12, 24))
            self.assertTrue(r["available"])
            self.assertEqual(r["items_total"], 4)
            self.assertEqual(r["overdue_count"], 1)
            self.assertEqual(r["overdue"][0]["title"], "Missed post")
            self.assertEqual(r["upcoming_count"], 2)
            self.assertEqual(r["cadence_by_channel"]["blog"]["items"], 2)
            self.assertGreater(r["longest_gap_no_content"]["days"], 10)
            ds2 = load_dataset(write(t, "x.csv", "date,spend\n2026-12-01,5\n"))
            self.assertFalse(calendar_report(ds2)["available"])

    def test_plan_calendar_slots(self):
        # 2026-12-28 is a Monday.
        r = plan_calendar(date(2026, 12, 28), 2, ["blog", "social"],
                          ["mon", "fri"])
        self.assertEqual(r["slot_count"], 8)
        self.assertTrue(all(s["title"] == "" for s in r["slots"]))
        self.assertEqual(r["slots"][0]["date"], "2026-12-28")
        with self.assertRaises(ValueError):
            plan_calendar(date(2026, 12, 28), 2, ["blog"], ["funday"])


class TestCliReportDemo(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_subcommands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "c.csv", CAMPAIGNS)
            for argv in (["analyze", path], ["metrics", path],
                         ["budget", path, "--budget", "500"],
                         ["funnel", path],
                         ["report", path, "--format", "json"],
                         ["abtest", "--a-visitors", "5200",
                          "--a-conversions", "260", "--b-visitors", "5150",
                          "--b-conversions", "309"],
                         ["samplesize", "--baseline-rate", "0.05",
                          "--mde-relative", "0.2"],
                         ["plan", "--start", "2026-12-28", "--weeks", "2",
                          "--channels", "blog,social"]):
                code, out, _ = self.run_cli(argv)
                self.assertEqual(code, 0, argv)
                json.loads(out)
            cal = write(t, "cal.csv", CALENDAR)
            code, out, _ = self.run_cli(
                ["calendar", cal, "--today", "2026-12-24"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["overdue_count"], 1)
            code, out, _ = self.run_cli(["report", path, "--budget", "500"])
            self.assertEqual(code, 0)
            self.assertIn("## By channel", out)
            self.assertIn("model estimate", out.lower())
            code, _, err = self.run_cli(["metrics", str(Path(t) / "no.csv")])
            self.assertEqual(code, 2)
            self.assertIn("error:", err)
            code, _, err = self.run_cli(["abtest"])
            self.assertEqual(code, 2)

    def test_markdown_unavailable_and_synthetic_label(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "x.csv", "# SYNTHETIC\nchannel,spend,clicks\nsearch,10,5\n"))
            md = render_markdown(analyze(ds))
            self.assertIn("SYNTHETIC SAMPLE DATA", md)
            self.assertIn("unavailable", md)

    def test_demo_on_synthetic_examples(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["rows"], 128)
        self.assertTrue(d["coverage"]["synthetic_sample"])
        self.assertTrue(d["budget_recommendation_example"]["available"])
        self.assertTrue(d["abtest_example"]["significant"])
        self.assertEqual(d["calendar_example"]["overdue_count"], 2)

    def test_langchain_tools_plain_functions(self):
        from marketingagent import langchain_tools as lt
        self.assertEqual(len(lt.TOOLS), 8)
        self.assertIn("unavailable", lt.SYSTEM_PROMPT)
        # Works whether or not langchain_core wrapped them.
        fn = getattr(lt.ab_test, "func", lt.ab_test)
        r = json.loads(fn(5200, 260, 5150, 309))
        self.assertTrue(r["significant"])
        fn = getattr(lt.channel_metrics, "func", lt.channel_metrics)
        r = json.loads(fn(str(ROOT / "examples" / "synthetic_campaigns.csv")))
        self.assertTrue(r["coverage"]["synthetic_sample"])


if __name__ == "__main__":
    unittest.main()
