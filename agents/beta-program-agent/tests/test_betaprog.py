import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from betaprog.cli import main
from betaprog.core import (BetaError, add_exit_criterion, add_feedback,
                           add_tester, add_wave, empty_store, exit_readiness,
                           load_store, mask_email, roster_summary,
                           severity_score, triage)
from betaprog.langchain_tools import TOOLS, feedback_triage
from betaprog.report import build_report, render_markdown

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "synthetic_beta.json"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestRosterAndWaves(unittest.TestCase):
    def test_pii_masked_everywhere(self):
        s = load_store(SAMPLE)
        blob = json.dumps(build_report(s)) + render_markdown(build_report(s))
        self.assertNotIn("tester1@example.com", blob)
        self.assertNotIn("Sample Tester One", blob)
        self.assertIn("t***@example.com", blob)
        self.assertEqual(mask_email("erik@example.com"), "e***@example.com")
        self.assertEqual(mask_email(None), "unavailable")

    def test_wave_fill_and_capacity_gate(self):
        s = load_store(SAMPLE)
        waves = {w["id"]: w for w in roster_summary(s)["waves"]}
        self.assertEqual(waves["WAVE-1"]["assigned"], 6)
        self.assertEqual(waves["WAVE-1"]["fill_pct"], 60.0)
        small = empty_store()
        add_wave(small, "Tiny", capacity=1)
        add_tester(small, email="a@example.com", wave_id="WAVE-1")
        with self.assertRaises(BetaError):
            add_tester(small, email="b@example.com", wave_id="WAVE-1")

    def test_tester_validation(self):
        s = empty_store()
        with self.assertRaises(BetaError):
            add_tester(s)  # no name/email
        with self.assertRaises(BetaError):
            add_tester(s, email="a@example.com", wave_id="WAVE-99")
        view = add_tester(s, name="Jane Doe", email="jane@example.com")
        self.assertEqual(view["name_masked"], "J. D.")
        self.assertNotIn("email", view)


class TestTriageAndSeverity(unittest.TestCase):
    def test_demo_triage_numbers(self):
        t = triage(load_store(SAMPLE))
        self.assertEqual(t["by_category"]["bug"], 3)
        self.assertEqual(t["by_sentiment_supplied"],
                         {"positive": 2, "neutral": 1, "negative": 3,
                          "untagged": 1})
        self.assertEqual(t["bugs_by_severity_band"]["critical"], 1)
        self.assertEqual(t["bugs_unscored"], 1)
        self.assertEqual(t["mean_bug_severity"], 16.0)  # (20+12)/2
        self.assertEqual(t["open_critical_high_bugs"], ["FB-1", "FB-2"])

    def test_severity_bands_and_missing_unavailable(self):
        self.assertEqual(severity_score({"impact": 5, "frequency": 4}),
                         {"value": 20.0, "band": "critical",
                          "available": True, "reason": None})
        self.assertEqual(severity_score({"impact": 1, "frequency": 2})
                         ["band"], "low")
        missing = severity_score({"impact": 5, "frequency": None})
        self.assertFalse(missing["available"])
        self.assertIsNone(missing["value"])

    def test_sentiment_supplied_never_inferred(self):
        s = empty_store()
        fb = add_feedback(s, "This is terrible and broken", category="bug")
        self.assertIsNone(fb["sentiment"])  # not inferred from text
        with self.assertRaises(BetaError):
            add_feedback(s, "X", sentiment="angry")
        with self.assertRaises(BetaError):
            add_feedback(s, "X", impact=9)


class TestExitCriteria(unittest.TestCase):
    def test_demo_exit_readiness(self):
        e = exit_readiness(load_store(SAMPLE))
        self.assertEqual(e["met"], 1)
        self.assertEqual(e["unmet"], ["EXIT-2", "EXIT-3"])
        self.assertEqual(e["unavailable"], ["EXIT-4"])
        self.assertFalse(e["ready_for_human_decision"])
        self.assertFalse(e["beta_exit_executed"])

    def test_all_met_ready_for_human_only(self):
        s = empty_store()
        add_exit_criterion(s, "Active testers", target=10, current=12)
        e = exit_readiness(s)
        self.assertTrue(e["ready_for_human_decision"])
        self.assertFalse(e["beta_exit_executed"])
        self.assertFalse(exit_readiness(empty_store())
                         ["ready_for_human_decision"])


class TestCliAndReport(unittest.TestCase):
    def test_demo_synthetic_numbers(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["roster"]["testers"], 6)
        self.assertFalse(d["invites_sent_by_agent"])

    def test_add_list_triage_roundtrip_masked(self):
        with tempfile.TemporaryDirectory() as t:
            store = str(Path(t) / "store.json")
            code, _, _ = run_cli(["add", "wave", "--store", store,
                                  "--name", "Cohort A", "--capacity", "5"])
            self.assertEqual(code, 0)
            code, out, _ = run_cli(["add", "tester", "--store", store,
                                    "--name", "Jane Doe",
                                    "--email", "jane@example.com",
                                    "--wave-id", "WAVE-1"])
            self.assertEqual(code, 0)
            self.assertNotIn("jane@example.com", out)
            code, out, _ = run_cli(["list", "--store", store])
            self.assertNotIn("jane@example.com", out)
            self.assertIn("j***@example.com", out)

    def test_cli_errors_exit_2(self):
        code, _, err = run_cli(["triage", "--store", "/nonexistent/x.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_markdown_and_langchain_tools(self):
        md = render_markdown(build_report(load_store(SAMPLE)))
        self.assertIn("SYNTHETIC", md)
        self.assertIn("PII masked", md)
        self.assertEqual(len(TOOLS), 4)
        t = json.loads(feedback_triage(str(SAMPLE))
                       if not hasattr(feedback_triage, "invoke")
                       else feedback_triage.invoke(
                           {"store_path": str(SAMPLE)}))
        self.assertEqual(t["bugs"], 3)


if __name__ == "__main__":
    unittest.main()
