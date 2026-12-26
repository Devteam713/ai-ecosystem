import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from specops.assets import exposure_register, score_asset
from specops.cli import main
from specops.hardening import DEFAULT_CHECKLIST, score_run
from specops.incident import (add_timeline_entry, create_incident,
                              incident_metrics, summarize_incidents,
                              transition)
from specops.intel import assess_indicator, intel_summary
from specops.io_utils import InputError
from specops.sentenial import summarize_reports
from specops.tabletop import run_tabletop

ROOT = Path(__file__).resolve().parent.parent


class TestAssets(unittest.TestCase):
    def test_exposure_scoring_hand_checked(self):
        # internet 50 + critical 30 - 2 controls*5 = 70
        a = score_asset({"name": "site", "exposure": "internet",
                         "criticality": "critical",
                         "controls": "mfa;logging"})
        self.assertEqual(a["exposure_score"], 70)
        self.assertEqual(a["score_band"], "critical")
        self.assertEqual(a["control_gaps"],
                         ["patching", "backup", "encryption",
                          "least_privilege"])
        # internal 20 + low 5 - 4 controls capped at -20 = 5
        b = score_asset({"name": "box", "exposure": "internal",
                         "criticality": "low",
                         "controls": ["mfa", "patching", "backup", "logging",
                                      "encryption"]})
        self.assertEqual(b["exposure_score"], 5)
        self.assertEqual(b["score_band"], "low")

    def test_register_summary_and_validation(self):
        reg = exposure_register([
            {"name": "a", "exposure": "internet", "criticality": "high",
             "owner": "erik", "controls": "mfa"},
            {"name": "b", "exposure": "internal", "criticality": "low",
             "controls": ""}])
        # a: 50+20-5=65, b: 20+5-0=25, avg 45
        self.assertEqual(reg["average_exposure_score"], 45.0)
        self.assertEqual(reg["max_exposure_score"], 65)
        self.assertEqual(reg["internet_facing"], ["a"])
        self.assertEqual(reg["unassigned_owners"], ["b"])
        with self.assertRaises(InputError):
            score_asset({"name": "x", "exposure": "dmz"})
        with self.assertRaises(InputError):
            exposure_register([])


class TestHardening(unittest.TestCase):
    def test_score_and_overdue_hand_checked(self):
        run = score_run([
            {"id": "1", "category": "identity", "result": "pass",
             "due_date": "2026-12-01"},
            {"id": "2", "category": "identity", "result": "fail",
             "due_date": "2026-12-10"},
            {"id": "3", "category": "network", "result": "fail",
             "due_date": "2027-01-15"},
            {"id": "4", "category": "data", "result": "na",
             "due_date": "2026-11-01"},
            {"id": "5", "category": "logging", "result": "pass",
             "due_date": "2026-12-05"},
        ], as_of="2026-12-24")
        # 2 pass / (2+2) = 50%, na excluded
        self.assertEqual(run["score_pct"], 50.0)
        self.assertEqual(run["na"], 1)
        # only item 2 overdue (14 days); future fail and past na are not
        self.assertEqual(run["overdue_count"], 1)
        self.assertEqual(run["overdue"][0]["id"], "2")
        self.assertEqual(run["overdue"][0]["days_overdue"], 14)
        self.assertIn("not an official CIS", run["note"])

    def test_invalid_result_and_template(self):
        with self.assertRaises(InputError):
            score_run([{"id": "1", "result": "maybe"}])
        self.assertGreaterEqual(len(DEFAULT_CHECKLIST), 10)
        all_na = score_run([{"id": "1", "result": "na"}],
                           as_of="2026-12-24")
        self.assertIsNone(all_na["score_pct"])


class TestIncident(unittest.TestCase):
    def test_phase_transitions(self):
        inc = create_incident("INC-9", "test")
        transition(inc, "contain", "2026-12-24T10:00:00Z")
        self.assertEqual(inc["phase"], "contain")
        with self.assertRaises(InputError):  # skip
            transition(inc, "recover")
        with self.assertRaises(InputError):  # backward
            transition(inc, "detect")
        transition(inc, "eradicate", "2026-12-24T12:00:00Z")
        transition(inc, "recover", "2026-12-24T20:00:00Z")
        self.assertEqual(inc["recovered_at"], "2026-12-24T20:00:00+00:00")

    def test_mttd_mttr_and_timeline_durations(self):
        inc = create_incident("INC-1", "phish",
                              occurred_at="2026-12-20T08:00:00Z")
        inc["detected_at"] = "2026-12-20T10:00:00Z"
        inc["recovered_at"] = "2026-12-21T10:00:00Z"
        add_timeline_entry(inc, "2026-12-20T10:00:00Z", "triaged",
                           phase="detect")
        add_timeline_entry(inc, "2026-12-20T12:00:00Z", "contained",
                           phase="contain")
        m = incident_metrics(inc)
        self.assertEqual(m["mttd"]["value_hours"], 2.0)
        self.assertEqual(m["mttr"]["value_hours"], 24.0)
        self.assertEqual(m["entry_durations"][0]["hours"], 2.0)

    def test_missing_timestamps_unavailable_not_invented(self):
        summary = summarize_incidents([create_incident("I", "x")])
        self.assertIsNone(summary["mean_mttd_hours"])
        self.assertFalse(summary["incidents"][0]["mttd"]["available"])
        self.assertIn("occurred_at",
                      summary["incidents"][0]["mttd"]["reason"])


class TestIntel(unittest.TestCase):
    def test_staleness_bands_hand_checked(self):
        as_of = "2026-12-24"
        fresh = assess_indicator(
            {"indicator": "a", "confidence": "high",
             "first_seen": "2026-12-22"}, as_of=as_of)
        self.assertEqual((fresh["status"], fresh["age_days"],
                          fresh["actionable"]), ("fresh", 2, True))
        aging = assess_indicator(
            {"indicator": "b", "confidence": "medium",
             "first_seen": "2026-12-01"}, as_of=as_of)
        self.assertEqual((aging["status"], aging["age_days"]),
                         ("aging", 23))
        stale = assess_indicator(
            {"indicator": "c", "confidence": "high",
             "first_seen": "2026-10-15"}, as_of=as_of)
        self.assertEqual((stale["status"], stale["actionable"]),
                         ("stale", False))
        expired = assess_indicator(
            {"indicator": "d", "confidence": "high",
             "first_seen": "2026-12-20", "expires_at": "2026-12-01"},
            as_of=as_of)
        self.assertEqual(expired["status"], "expired")
        low = assess_indicator(
            {"indicator": "e", "confidence": "low",
             "first_seen": "2026-12-23"}, as_of=as_of)
        self.assertFalse(low["actionable"])  # fresh but low confidence

    def test_summary_counts_and_validation(self):
        s = intel_summary([
            {"indicator": "a", "source": "feed1", "confidence": "high",
             "first_seen": "2026-12-22"},
            {"indicator": "b", "source": "feed1", "confidence": "low",
             "first_seen": "2026-10-01"},
        ], as_of="2026-12-24")
        self.assertEqual(s["actionable_count"], 1)
        self.assertEqual(s["by_source"], {"feed1": 2})
        with self.assertRaises(InputError):
            assess_indicator({"indicator": "x", "confidence": "certain",
                              "first_seen": "2026-12-01"})


class TestTabletop(unittest.TestCase):
    def test_scoring_hand_checked(self):
        scenario = {"name": "t", "injects": [
            {"id": "INJ-1", "prompt": "p1", "rubric": [
                {"criterion": "isolate", "points": 10},
                {"criterion": "preserve evidence", "points": 5}]},
            {"id": "INJ-2", "prompt": "p2", "rubric": [
                {"criterion": "restore test", "points": 10}]},
        ]}
        result = run_tabletop(scenario, [
            {"inject_id": "INJ-1", "decision": "unplug it",
             "criteria_met": ["Isolate", "made-up criterion"]}])
        # earned 10 of 25 = 40%; unknown criterion not credited
        self.assertEqual(result["total_earned_points"], 10)
        self.assertEqual(result["score_pct"], 40.0)
        self.assertEqual(result["grade"], "needs work")
        self.assertEqual(result["unanswered_injects"], ["INJ-2"])
        self.assertEqual(
            result["injects"][0]["unknown_criteria_claimed"],
            ["made-up criterion"])


class TestSentenial(unittest.TestCase):
    def test_parse_counts(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, "r.json").write_text(json.dumps({
                "alerts": [{"severity": "high", "status": "open"},
                           {"severity": "low", "status": "closed"}],
                "findings": [{"severity": "critical", "status": "open"}]}))
            Path(t, "n.md").write_text("# notes\n")
            Path(t, "bad.json").write_text("{not json")
            out = summarize_reports(t)
        self.assertTrue(out["available"])
        self.assertEqual(out["total_items"], 3)
        self.assertEqual(out["severity_counts"],
                         {"critical": 1, "high": 1, "low": 1})
        self.assertEqual(out["status_counts"], {"open": 2, "closed": 1})
        self.assertEqual(len(out["json_files_failed"]), 1)

    def test_missing_dir_unavailable_not_zero(self):
        out = summarize_reports("/nonexistent/definitely-not-here")
        self.assertFalse(out["available"])
        self.assertIn("not found", out["reason"])
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(summarize_reports(t)["available"])


class TestCLIAndDemo(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_demo_synthetic_numbers(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        # hand-checked in examples: scores 70/50/35/10/40/55, avg 43.33
        self.assertEqual(demo["assets"]["average_exposure_score"], 43.33)
        self.assertEqual(demo["assets"]["max_exposure_score"], 70)
        self.assertEqual(demo["hardening"]["score_pct"], 60.0)
        self.assertEqual(demo["hardening"]["overdue_count"], 1)
        self.assertEqual(demo["incidents"]["mean_mttd_hours"], 2.0)
        self.assertEqual(demo["incidents"]["mean_mttr_hours"], 24.0)
        self.assertEqual(demo["intel"]["actionable_count"], 2)
        self.assertEqual(demo["tabletop"]["score_pct"], 70.0)
        self.assertEqual(demo["sentenial"]["total_items"], 4)
        self.assertFalse(
            demo["sentenial_missing_dir_example"]["available"])

    def test_cli_subcommands_and_errors(self):
        ex = ROOT / "examples"
        for argv in (["assets", str(ex / "synthetic_assets.csv")],
                     ["hardening", str(ex / "synthetic_hardening.json"),
                      "--as-of", "2026-12-24"],
                     ["checklist-template"],
                     ["incident", str(ex / "synthetic_incidents.json")],
                     ["intel", str(ex / "synthetic_intel.csv"),
                      "--as-of", "2026-12-24"],
                     ["tabletop", str(ex / "synthetic_tabletop.json")],
                     ["sentenial", str(ex / "synthetic_sentenial_reports")]):
            code, out, _ = self.run_cli(argv)
            self.assertEqual(code, 0, argv)
            json.loads(out)
        code, _, err = self.run_cli(["assets", "/nonexistent.csv"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_langchain_tools_plain_and_learning_agent(self):
        from specops.langchain_tools import TOOLS, asset_exposure
        self.assertEqual(len(TOOLS), 6)
        fn = getattr(asset_exposure, "func", asset_exposure)
        result = json.loads(fn(str(ROOT / "examples" /
                                   "synthetic_assets.csv")))
        self.assertTrue(result["synthetic"])
        import importlib.util
        _spec = importlib.util.spec_from_file_location(
            "special_ops_agent_learning", ROOT / "learning.py")
        learning = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(learning)
        self.assertEqual(learning.AGENT, "special-ops-agent")


if __name__ == "__main__":
    unittest.main()
