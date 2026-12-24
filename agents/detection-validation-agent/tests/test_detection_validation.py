import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from detection_validation.cli import main
from detection_validation.register import (RegisterError, append_record,
                                           latest_results, load_register,
                                           normalize_case, normalize_result)
from detection_validation.report import analyze, render_markdown
from detection_validation.schedule import retest_schedule
from detection_validation.scoring import coverage_summary, gap_scoring

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def write(tmp, name, obj):
    p = Path(tmp) / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj),
                 encoding="utf-8")
    return str(p)


def case(cid="DV-1", **kw):
    base = {"case_id": cid, "technique_id": "T1059.001",
            "tactic": "execution", "expected_telemetry": "edr",
            "expected_alert": "script alert", "safety_notes": "test host",
            "authorization_ref": "AUTH-1"}
    base.update(kw)
    return base


class TestRegister(unittest.TestCase):
    def test_synthetic_register_refuses_unauthorized_case(self):
        reg = load_register(EXAMPLES / "synthetic_cases.json",
                            EXAMPLES / "synthetic_results.json")
        self.assertTrue(reg["synthetic"])
        self.assertEqual(reg["coverage"]["valid_cases"], 7)
        self.assertEqual(reg["coverage"]["invalid_cases"], 1)
        self.assertIn("DV-008", reg["invalid_cases"][0])
        self.assertIn("authorization_ref", reg["invalid_cases"][0])
        self.assertEqual(reg["unmatched_result_case_ids"], ["DV-999"])

    def test_authorization_and_technique_required(self):
        c, err = normalize_case(case(authorization_ref=""))
        self.assertIsNone(c)
        self.assertIn("authorization_ref required", err)
        c, err = normalize_case(case(technique_id="not-a-technique"))
        self.assertIsNone(c)
        self.assertIn("technique_id", err)
        c, err = normalize_case(case(technique_id="t1078"))
        self.assertIsNone(err)
        self.assertEqual(c["technique_id"], "T1078")  # normalized

    def test_duplicate_case_refused_and_csv(self):
        with tempfile.TemporaryDirectory() as t:
            f = write(t, "r.json", {"cases": [case(), case()]})
            reg = load_register(f)
            self.assertEqual(len(reg["cases"]), 1)
            self.assertIn("duplicate", reg["invalid_cases"][0])
            csv_f = write(t, "r.csv",
                          "# SYNTHETIC sample\n"
                          "id,technique,auth_ref,tactic\n"
                          "DV-9,T1078,AUTH-9,initial-access\n")
            reg = load_register(csv_f)
            self.assertTrue(reg["synthetic"])
            self.assertEqual(reg["cases"][0]["case_id"], "DV-9")
            self.assertIn("expected_telemetry",
                          reg["cases"][0]["missing_fields"])

    def test_secret_shaped_and_payload_fields_refused_not_echoed(self):
        secret = "sk-" + "A" * 24
        c, err = normalize_case(case(safety_notes=f"key is {secret}"))
        self.assertIsNone(c)
        self.assertNotIn(secret, err)
        c, err = normalize_case({**case(), "payload": "anything"})
        self.assertIsNone(c)
        self.assertIn("forbidden field", err)
        r, err = normalize_result({"case_id": "DV-1", "outcome": "detected",
                                   "notes": "password=hunter2example"})
        self.assertIsNone(r)
        self.assertNotIn("hunter2example", err)


class TestResultsScoring(unittest.TestCase):
    def _synthetic(self):
        reg = load_register(EXAMPLES / "synthetic_cases.json",
                            EXAMPLES / "synthetic_results.json")
        return reg["cases"], reg["results"]

    def test_latest_result_wins(self):
        _, results = self._synthetic()
        latest = latest_results(results)
        self.assertEqual(latest["DV-004"]["outcome"], "detected")
        self.assertEqual(latest["DV-004"]["run_date"], "2026-12-15")

    def test_coverage_and_ttd(self):
        cases, results = self._synthetic()
        s = coverage_summary(cases, results)
        self.assertEqual((s["tested"], s["detected"], s["partial"],
                          s["missed"], s["untested"]), (6, 3, 1, 2, 1))
        self.assertEqual(s["detection_rate"], 0.5833)
        self.assertEqual(s["gap_score"], 41.7)
        self.assertEqual(s["untested_case_ids"], ["DV-006"])
        ttd = s["time_to_detect_minutes"]
        self.assertEqual((ttd["n"], ttd["median"], ttd["max"]), (3, 12.0, 45.0))

    def test_gap_scoring_by_tactic_untested_unavailable(self):
        cases, results = self._synthetic()
        g = gap_scoring(cases, results)
        self.assertEqual(g["by_tactic"]["initial-access"]["gap_score"], 0.0)
        self.assertEqual(g["by_tactic"]["exfiltration"]["gap_score"], 100.0)
        self.assertEqual(g["by_tactic"]["execution"]["gap_score"], 50.0)
        impact = g["by_tactic"]["impact"]  # DV-006 never tested
        self.assertIsNone(impact["detection_rate"])
        self.assertIsNone(impact["gap_score"])
        self.assertEqual(g["worst_tactic_gaps"][0]["tactic"], "exfiltration")
        self.assertEqual(g["by_technique"]["T1486"]["tested"], 0)

    def test_missed_ttd_discarded_and_timestamp_ttd(self):
        r, err = normalize_result({"case_id": "DV-1", "outcome": "missed",
                                   "time_to_detect_minutes": 30})
        self.assertIsNone(err)
        self.assertIsNone(r["time_to_detect_minutes"])
        r, err = normalize_result(
            {"case_id": "DV-1", "outcome": "detected",
             "started_at": "2026-12-24T10:00:00",
             "detected_at": "2026-12-24T10:20:00"})
        self.assertEqual(r["time_to_detect_minutes"], 20.0)
        self.assertEqual(r["ttd_source"],
                         "computed_from_supplied_timestamps")
        r, err = normalize_result({"case_id": "DV-1", "outcome": "maybe"})
        self.assertIsNone(r)
        self.assertIn("outcome must be", err)

    def test_no_results_everything_unavailable(self):
        cases, _ = self._synthetic()
        s = coverage_summary(cases, [])
        self.assertEqual(s["tested"], 0)
        self.assertIsNone(s["detection_rate"])
        self.assertIsNone(s["time_to_detect_minutes"]["median"])
        self.assertIn("no supplied time-to-detect",
                      s["time_to_detect_minutes"]["unavailable_reason"])


class TestSchedule(unittest.TestCase):
    def test_synthetic_schedule(self):
        reg = load_register(EXAMPLES / "synthetic_cases.json",
                            EXAMPLES / "synthetic_results.json")
        sch = retest_schedule(reg["cases"], reg["results"],
                              as_of=date(2026, 12, 24))
        rows = {r["case_id"]: r for r in sch["rows"]}
        self.assertEqual(rows["DV-006"]["status"], "overdue")  # never run
        self.assertIn("never_run", rows["DV-006"]["reason"])
        self.assertEqual(rows["DV-005"]["status"], "overdue")  # missed cap
        self.assertEqual(rows["DV-005"]["due_date"], "2026-11-19")
        self.assertEqual(rows["DV-001"]["status"], "scheduled")
        self.assertEqual(rows["DV-001"]["due_date"], "2027-03-10")
        self.assertEqual(sch["overdue"], 2)

    def test_undated_result_unavailable_and_due_soon(self):
        cases = [normalize_case(case())[0],
                 normalize_case(case("DV-2"))[0]]
        results = [normalize_result({"case_id": "DV-1",
                                     "outcome": "detected"})[0],
                   normalize_result({"case_id": "DV-2",
                                     "outcome": "detected",
                                     "run_date": "2026-10-01"})[0]]
        sch = retest_schedule(cases, results, as_of=date(2026, 12, 24))
        rows = {r["case_id"]: r for r in sch["rows"]}
        self.assertEqual(rows["DV-1"]["status"], "unavailable")
        self.assertIsNone(rows["DV-1"]["due_date"])
        self.assertEqual(rows["DV-2"]["status"], "due_soon")  # due 12-30
        self.assertEqual(rows["DV-2"]["due_date"], "2026-12-30")


class TestAppendAndCli(unittest.TestCase):
    def test_append_case_and_result_round_trip(self):
        with tempfile.TemporaryDirectory() as t:
            reg_path = str(Path(t) / "reg.json")
            out = append_record(reg_path, "case", case())
            self.assertEqual(out["cases"], 1)
            with self.assertRaises(RegisterError):
                append_record(reg_path, "case", case())  # duplicate
            with self.assertRaises(RegisterError):
                append_record(reg_path, "case",
                              case("DV-2", authorization_ref=""))
            with self.assertRaises(RegisterError):
                append_record(reg_path, "result",
                              {"case_id": "DV-404", "outcome": "detected"})
            append_record(reg_path, "result",
                          {"case_id": "DV-1", "outcome": "partial",
                           "run_date": "2026-12-24",
                           "time_to_detect_minutes": 9})
            reg = load_register(reg_path)
            self.assertEqual(len(reg["cases"]), 1)
            self.assertEqual(reg["results"][0]["outcome"], "partial")

    def test_cli_demo_report_and_errors(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(buf.getvalue())
        self.assertTrue(demo["synthetic"])
        self.assertEqual(demo["summary"]["tested"], 6)
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(
                ["report", str(EXAMPLES / "synthetic_cases.json"),
                 "--results", str(EXAMPLES / "synthetic_results.json"),
                 "--as-of", "2026-12-24"]), 0)
        md = buf.getvalue()
        self.assertIn("SYNTHETIC", md)
        self.assertIn("DV-008", md)  # refused row named in report
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["coverage", "/nonexistent.json"]), 2)
        self.assertIn("error:", err.getvalue())

    def test_markdown_and_analyze_shape(self):
        reg = load_register(EXAMPLES / "synthetic_cases.json",
                            EXAMPLES / "synthetic_results.json")
        result = analyze(reg, as_of=date(2026, 12, 24))
        self.assertIn("executes nothing", result["boundary"])
        md = render_markdown(result)
        self.assertIn("Gap score by tactic", md)
        self.assertIn("unavailable", md)  # impact tactic, untested


if __name__ == "__main__":
    unittest.main()
