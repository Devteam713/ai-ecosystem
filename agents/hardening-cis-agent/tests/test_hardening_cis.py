import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hardening_cis.backlog import remediation_backlog
from hardening_cis.catalog import BY_ID, CATALOG, catalog
from hardening_cis.cli import main
from hardening_cis.ingest import IngestError, load_results
from hardening_cis.report import analyze, render_markdown
from hardening_cis.safety import defang, secret_shape
from hardening_cis.scoring import dedupe, score_report
from hardening_cis.trend import trend

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


class TestCatalog(unittest.TestCase):
    def test_catalog_shape(self):
        self.assertEqual(len(CATALOG), 27)
        self.assertEqual(len(BY_ID), 27)
        for c in CATALOG:
            self.assertTrue(c["control_id"].startswith("HC-"))
            self.assertIn(c["severity"],
                          ("critical", "high", "medium", "low"))
            self.assertTrue(c["check"] and c["remediation"])

    def test_catalog_filter(self):
        crit = catalog(severity="critical")
        self.assertTrue(all(c["severity"] == "critical"
                            for c in crit["controls"]))
        auth = catalog(category="authentication")
        self.assertEqual(auth["control_count"], 3)


class TestIngestScoring(unittest.TestCase):
    def test_synthetic_intake_dedupe_scores(self):
        ds = load_results(EXAMPLES / "synthetic_results.json")
        self.assertTrue(ds.synthetic)
        self.assertEqual(ds.coverage["rows_supplied"], 16)
        self.assertEqual(ds.coverage["rows_unknown_control_id"], 1)
        self.assertEqual(ds.coverage["rows_result_unavailable"], 1)
        d = dedupe(ds.rows)
        self.assertEqual(d["unique_host_controls"], 14)
        self.assertEqual(d["duplicates_merged"], 1)
        self.assertEqual(d["unkeyable_rows"], 1)
        scores = score_report(d["register"])
        self.assertEqual(scores["overall"]["counts"],
                         {"pass": 6, "fail": 6, "na": 1, "unavailable": 1})
        self.assertEqual(scores["overall"]["score_percent"], 50.0)
        web = scores["per_host"]["web-01.example"]
        self.assertEqual(web["catalog_controls_assessed"], 8)
        self.assertEqual(len(web["not_assessed_control_ids"]), 19)

    def test_csv_aliases_and_synthetic_label(self):
        ds = load_results(EXAMPLES / "synthetic_results.csv")
        self.assertTrue(ds.synthetic)
        self.assertEqual(ds.coverage["mapped_fields"]["host"], "hostname")
        self.assertEqual(ds.coverage["mapped_fields"]["control_id"],
                         "check_id")
        self.assertEqual(ds.rows[2]["result"], "pass")  # compliant

    def test_unknown_result_is_unavailable_not_pass(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "r.json", json.dumps(
                [{"host": "a.example", "control_id": "HC-1.1",
                  "result": "maybe"}]))
            ds = load_results(f)
            self.assertIsNone(ds.rows[0]["result"])
            scores = score_report(dedupe(ds.rows)["register"])
            self.assertIsNone(scores["overall"]["score_percent"])

    def test_latest_checked_at_wins_with_conflict_flag(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "r.json", json.dumps([
                {"host": "a.example", "control_id": "HC-1.1",
                 "result": "fail", "checked_at": "2026-12-01"},
                {"host": "a.example", "control_id": "HC-1.1",
                 "result": "pass", "checked_at": "2026-12-20"},
            ]))
            d = dedupe(load_results(f).rows)
            self.assertEqual(d["register"][0]["result"], "pass")
            self.assertTrue(d["register"][0]["result_conflict"])

    def test_secret_shaped_row_refused_not_echoed(self):
        secret = "sk-" + "A" * 32
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "r.json", json.dumps([
                {"host": "a.example", "control_id": "HC-1.1",
                 "result": "pass", "evidence": f"key {secret}"},
                {"host": "a.example", "control_id": "HC-1.2",
                 "result": "fail"},
            ]))
            ds = load_results(f)
            self.assertEqual(len(ds.coverage["rows_refused_secret_shaped"]), 1)
            self.assertEqual(ds.coverage["rows_accepted"], 1)
            self.assertNotIn(secret, json.dumps(ds.coverage))
            self.assertEqual(secret_shape(secret), "api_key_prefix")

    def test_map_override_and_bad_map(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "r.csv", "box,ref,outcome\na.example,HC-1.1,pass\n")
            ds = load_results(f, map_override="host=box,control_id=ref,result=outcome")
            self.assertEqual(ds.rows[0]["result"], "pass")
            with self.assertRaises(IngestError):
                load_results(f, map_override="host=nope")
            with self.assertRaises(IngestError):
                load_results(f, map_override="bogus=box")


class TestBacklogTrendReportCli(unittest.TestCase):
    def _register(self, name="synthetic_results.json"):
        return dedupe(load_results(EXAMPLES / name).rows)["register"]

    def test_backlog_priority_and_unrankable(self):
        bl = remediation_backlog(self._register())
        top = bl["backlog"][0]
        self.assertEqual((top["host"], top["control_id"]),
                         ("web-01.example", "HC-1.2"))  # critical x internet
        self.assertEqual(top["priority_score"], 6.0)
        self.assertEqual(bl["backlog_count"], 5)
        self.assertEqual(len(bl["unrankable_fails"]), 1)  # HC-99.9
        scores = [i["priority_score"] for i in bl["backlog"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_backlog_unknown_exposure_fail_closed(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "r.json", json.dumps(
                [{"host": "a.example", "control_id": "HC-1.2",
                  "result": "fail"}]))
            bl = remediation_backlog(dedupe(load_results(f).rows)["register"])
            self.assertEqual(bl["backlog"][0]["priority_score"], 6.0)
            self.assertIn("exposure_unknown_fail_closed_as_internet",
                          bl["backlog"][0]["flags"])

    def test_trend_transitions_and_delta(self):
        t = trend(self._register("synthetic_results_baseline.json"),
                  self._register())
        self.assertEqual(t["transition_counts"]["improved"], 2)
        self.assertEqual(t["transition_counts"]["regressed"], 2)
        self.assertEqual(t["overall"]["baseline_score_percent"], 60.0)
        self.assertEqual(t["overall"]["current_score_percent"], 50.0)
        self.assertEqual(t["overall"]["delta_points"], -10.0)
        self.assertEqual(len(t["new_in_current"]), 4)
        self.assertEqual(len(t["missing_in_current"]), 0)

    def test_report_markdown_labels_synthetic_and_boundary(self):
        ds = load_results(EXAMPLES / "synthetic_results.json")
        base = load_results(EXAMPLES / "synthetic_results_baseline.json")
        md = render_markdown(analyze(ds, baseline_ds=base))
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertIn("authorized", md)
        self.assertIn("REGRESSED", md)
        self.assertIn("not verbatim CIS", md)

    def test_defang(self):
        self.assertEqual(defang("https://bad.example/x"),
                         "hxxps://bad[.]example/x")
        self.assertEqual(defang("a@bad.example"), "a[@]bad[.]example")

    def test_cli_demo_and_errors(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertTrue(demo["demo"])
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["scores"]["overall"]["score_percent"], 50.0)
        self.assertEqual(demo["catalog_control_count"], 27)
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            self.assertEqual(main(["score", "/nonexistent.json"]), 2)
        self.assertIn("error:", err.getvalue())


if __name__ == "__main__":
    unittest.main()
