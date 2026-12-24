import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from traffic.anomalies import daily_anomalies, detect_in_series
from traffic.attribution import attribution
from traffic.bots import bot_report, flag_rows
from traffic.cli import main
from traffic.funnel import funnel
from traffic.ingest import IngestError, load_dataset, parse_utm
from traffic.metrics import (compute_metrics, page_breakdowns,
                             source_breakdowns)
from traffic.patterns import patterns
from traffic.report import analyze, render_markdown

ROOT = Path(__file__).resolve().parent.parent


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


# Hand-checked fixture: 3 sessions, 2 visitors.
# S1 V1 google/cpc spring: / -> /pricing -> /signup(converted)
# S2 V1 direct: / (bounce)
# S3 V2 newsletter/email spring via UTM-only URL: / -> /pricing (bounce? no)
LOG = """timestamp,session_id,visitor_id,page,url,referrer,source,medium,campaign,event,converted,user_agent
2026-05-04 09:00:00,S1,V1,/,https://example.com/?utm_source=google&utm_medium=cpc&utm_campaign=spring,https://www.google.com/,google,cpc,spring,pageview,false,Mozilla/5.0 Chrome
2026-05-04 09:02:00,S1,V1,/pricing,https://example.com/pricing,,,,,pageview,false,Mozilla/5.0 Chrome
2026-05-04 09:05:00,S1,V1,/signup,https://example.com/signup,,,,,signup,true,Mozilla/5.0 Chrome
2026-05-05 10:00:00,S2,V1,/,https://example.com/,,,,,pageview,false,Mozilla/5.0 Chrome
2026-05-06 11:00:00,S3,V2,/,https://example.com/?utm_source=newsletter&utm_medium=email&utm_campaign=spring,,,,,pageview,false,Mozilla/5.0 Chrome
2026-05-06 11:03:00,S3,V2,/pricing,https://example.com/pricing,,,,,pageview,false,Googlebot/2.1
"""


class TestIngest(unittest.TestCase):
    def test_csv_mapping_synthetic_and_utm_fill(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", "# SYNTHETIC SAMPLE\n" + LOG))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.row_count, 6)
            # S3 row has no source columns; UTM in the URL fills them.
            s3 = [r for r in ds.rows if r["session_id"] == "S3"][0]
            self.assertEqual(s3["source"], "newsletter")
            self.assertEqual(s3["campaign"], "spring")
            self.assertIn("status_code", ds.coverage()["missing_fields"])

    def test_parse_utm(self):
        utm = parse_utm("https://x.com/p?utm_source=google&utm_medium=cpc"
                        "&utm_campaign=spring&utm_term=shoes")
        self.assertEqual(utm["utm_campaign"], "spring")
        self.assertEqual(parse_utm("https://x.com/p"), {})
        self.assertEqual(parse_utm(None), {})

    def test_json_and_alias_headers_and_map_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.json", json.dumps({"records": [
                {"Date Time": "2026-05-04T09:00:00", "Session": "S1",
                 "Page Path": "/pricing", "Referer": "https://bing.com/"}]}))
            ds = load_dataset(path)
            self.assertEqual(ds.rows[0]["page"], "/pricing")
            self.assertEqual(ds.rows[0]["session_id"], "S1")
            odd = write(t, "odd.csv", "when,where\n2026-05-04 09:00:00,/\n")
            ds2 = load_dataset(odd, map_override="timestamp=when,page=where")
            self.assertEqual(ds2.rows[0]["page"], "/")
            with self.assertRaises(IngestError):
                load_dataset(odd, map_override="page=nope")
            with self.assertRaises(IngestError):
                load_dataset(odd, map_override="bogus=where")
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))


class TestMetrics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "log.csv", LOG))

    def tearDown(self):
        self.tmp.cleanup()

    def test_sessions_bounce_conversion(self):
        m = compute_metrics(self.ds)
        self.assertEqual(m["sessions"]["value"], 3)
        self.assertEqual(m["unique_visitors"]["value"], 2)
        self.assertEqual(m["pages_per_session"]["value"], 2.0)
        self.assertAlmostEqual(m["bounce_rate_pct"]["value"], 33.33, places=2)
        self.assertEqual(m["converting_sessions"]["value"], 1)
        self.assertAlmostEqual(m["conversion_rate_pct"]["value"], 33.33,
                               places=2)
        # durations: S1 300s, S3 180s -> mean 240
        self.assertEqual(m["avg_session_duration_seconds"]["value"], 240.0)

    def test_derived_sessions_30min_gap_labeled(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "d.csv",
                "timestamp,visitor_id,page\n"
                "2026-05-04 09:00:00,V1,/\n"
                "2026-05-04 09:10:00,V1,/pricing\n"
                "2026-05-04 11:00:00,V1,/\n"))  # >30min gap -> new session
            m = compute_metrics(ds)
            self.assertEqual(m["sessions"]["value"], 2)
            self.assertIn("derived", m["session_basis"])
            self.assertFalse(m["conversion_rate_pct"]["available"])

    def test_missing_fields_unavailable_never_invented(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "x.csv", "page\n/\n/pricing\n"))
            m = compute_metrics(ds)
            for name in ("sessions", "bounce_rate_pct",
                         "conversion_rate_pct", "unique_visitors"):
                self.assertFalse(m[name]["available"], name)
                self.assertIsNone(m[name]["value"], name)
                self.assertTrue(m[name]["reason"], name)
            self.assertFalse(patterns(ds)["available"])
            self.assertFalse(daily_anomalies(ds)["available"])
            self.assertFalse(attribution(ds)["available"])

    def test_sources_pages_referrers(self):
        src = source_breakdowns(self.ds)
        by_sm = {e["segment"]: e for e in src["by_source_medium"]}
        self.assertEqual(by_sm["google / cpc"]["sessions"], 1)
        self.assertEqual(by_sm["google / cpc"]["conversion_rate_pct"], 100.0)
        self.assertEqual(by_sm["(direct) / (none)"]["bounce_rate_pct"], 100.0)
        self.assertEqual(by_sm["newsletter / email"]["sessions"], 1)
        pages = page_breakdowns(self.ds)
        top = {e["page"]: e["count"] for e in pages["top_pages"]}
        self.assertEqual(top, {"/": 3, "/pricing": 2, "/signup": 1})
        self.assertEqual(pages["top_referrers"][0]["referrer_domain"],
                         "www.google.com")
        self.assertEqual(pages["landing_pages"][0],
                         {"page": "/", "count": 3, "share_pct": 100.0})


class TestAttributionPatternsAnomaliesBotsFunnel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "log.csv", LOG))

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_vs_last_touch(self):
        # V1 first session google/cpc and converted there; S2 direct later
        # does not steal last-touch (last = converting session).
        a = attribution(self.ds)
        self.assertEqual(a["unit"], "visitor")
        self.assertEqual(a["converting_units"], 1)
        self.assertEqual(a["first_touch_source_medium"][0]["segment"],
                         "google / cpc")
        self.assertEqual(a["last_touch_campaign"][0]["segment"], "spring")
        self.assertIn("left-censored", a["caveat"])

    def test_patterns_hours_weekday_daily(self):
        p = patterns(self.ds)
        self.assertTrue(p["available"])
        self.assertEqual(p["peak_hour"]["hour"], 9)  # 3 hits at 09:xx
        self.assertEqual(sum(d["hits"] for d in p["daily"]), 6)
        self.assertEqual(len(p["by_hour"]), 24)

    def test_anomaly_spike_and_drop_and_small_n(self):
        points = [(f"2026-05-{d:02d}", 100.0) for d in range(1, 15)]
        points[5] = ("2026-05-06", 900.0)
        points[9] = ("2026-05-10", 5.0)
        r = detect_in_series(points)
        by_date = {a["date"]: a for a in r["anomalies"]}
        self.assertEqual(by_date["2026-05-06"]["direction"], "spike")
        self.assertIn("iqr", by_date["2026-05-10"]["flagged_by"])
        self.assertEqual(by_date["2026-05-10"]["direction"], "drop")
        self.assertFalse(detect_in_series([("a", 1.0)])["available"])

    def test_bot_heuristics_labeled_and_exclusion(self):
        report = bot_report(self.ds)
        self.assertEqual(report["flagged_hits"], 1)  # the Googlebot hit
        self.assertIn("heuristics", report["method"])
        flags = flag_rows(self.ds)
        self.assertTrue(any("ua_token:bot" in f for f in flags))
        m = compute_metrics(self.ds, exclude_bots=True)
        self.assertEqual(m["hits"], 5)
        # No UA column -> UA signal stated unavailable, not silently zero.
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "n.csv",
                                    "timestamp,session_id,page\n"
                                    "2026-05-04 09:00:00,S1,/\n"))
            self.assertIn("unavailable",
                          bot_report(ds)["user_agent_signal"])

    def test_funnel_ordered_and_no_steps_refusal(self):
        self.assertFalse(funnel(self.ds)["available"])
        fn = funnel(self.ds, steps=["/", "/pricing", "/signup"])
        counts = [s["sessions"] for s in fn["stages"]]
        self.assertEqual(counts, [3, 2, 1])
        self.assertAlmostEqual(fn["overall_conversion_pct"], 33.33, places=2)
        # Out-of-order steps do not count.
        fn2 = funnel(self.ds, steps=["/signup", "/pricing"])
        self.assertEqual([s["sessions"] for s in fn2["stages"]], [1, 0])


class TestReportCliDemo(unittest.TestCase):
    def test_report_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "log.csv", LOG))
            md = render_markdown(analyze(ds, funnel_steps=["/", "/signup"]))
            self.assertIn("# Web traffic report", md)
            self.assertIn("no live feed", md)
            self.assertIn("Bot heuristics", md)
            json.dumps(analyze(ds), default=str)

    def test_cli_subcommands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "log.csv", LOG)
            for cmd in ("analyze", "metrics", "sources", "pages",
                        "attribution", "patterns", "anomalies", "bots"):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main([cmd, path]), 0, cmd)
                json.loads(out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(
                    main(["funnel", path, "--steps", "/,/pricing,/signup"]), 0)
            self.assertEqual(json.loads(out.getvalue())
                             ["overall_conversion_pct"], 33.33)
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["report", path]), 0)
            self.assertIn("# Web traffic report", out.getvalue())
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["metrics", "/nope/missing.csv"]), 2)
            self.assertIn("error:", err.getvalue())

    def test_demo_on_labeled_synthetic_example(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertTrue(demo["coverage"]["synthetic_sample"])
        self.assertGreater(demo["metrics"]["sessions"]["value"], 0)
        labels = {(a["date"], a["direction"])
                  for a in demo["anomalies"]["anomalies"]}
        self.assertIn(("2026-05-17", "spike"), labels)
        self.assertIn(("2026-05-21", "drop"), labels)
        self.assertGreater(demo["bots"]["flagged_hits"], 0)
        # funnel overall == session conversion rate on the sample
        self.assertEqual(demo["funnel"]["overall_conversion_pct"],
                         demo["metrics"]["conversion_rate_pct"]["value"])

    def test_langchain_tools_plain_functions(self):
        from traffic import langchain_tools as lt
        self.assertEqual(len(lt.TOOLS), 5)
        self.assertIn("NO live feed", lt.SYSTEM_PROMPT)
        fn = lt.traffic_metrics
        path = str(ROOT / "examples" / "synthetic_traffic.csv")
        result = (fn.invoke({"path": path}) if hasattr(fn, "invoke")
                  else fn(path))
        self.assertGreater(
            json.loads(result)["metrics"]["sessions"]["value"], 0)


if __name__ == "__main__":
    unittest.main()
