import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from learncore import (LearnCoreError, add_lesson, add_task, adapt,
                       complete_task, define_param, detect_drift, due_tasks,
                       extract_lessons, fleet_status, log_experience,
                       read_audit, read_experiences, read_lessons,
                       read_params, record_feedback, register_agent,
                       training_report)
from learncore.cli import main as cli_main
from learncore.demo import run_demo
from learncore.langchain_tools import TOOLS


class LearnCoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def log_many(self, agent, feedbacks, task="do thing"):
        for i, fb in enumerate(feedbacks):
            log_experience(self.home, agent, task,
                           "success" if fb > 0 else "fail", fb,
                           timestamp=f"2026-01-{i + 1:02d}T00:00:00+00:00")

    # --- experience log -------------------------------------------------
    def test_log_and_read_roundtrip_with_metrics(self):
        rec = log_experience(self.home, "a1", "task x", "partial", 0.25,
                             notes="ok", metrics={"latency_s": 1.5})
        rows = read_experiences(self.home, "a1")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], rec["id"])
        self.assertEqual(rows[0]["metrics"]["latency_s"], 1.5)
        self.assertFalse(rows[0]["feedback_defaulted"])

    def test_feedback_defaults_from_outcome_and_is_labeled(self):
        rec = log_experience(self.home, "a1", "t", "fail")
        self.assertEqual(rec["feedback"], -1.0)
        self.assertTrue(rec["feedback_defaulted"])

    def test_validation_errors(self):
        with self.assertRaises(LearnCoreError):
            log_experience(self.home, "a1", "t", "great", 0)
        with self.assertRaises(LearnCoreError):
            log_experience(self.home, "a1", "t", "success", 1.5)
        with self.assertRaises(LearnCoreError):
            log_experience(self.home, "../evil", "t", "success", 0)
        with self.assertRaises(LearnCoreError):
            log_experience(self.home, "a1", "  ", "success", 0)

    def test_feedback_override_latest_wins_log_untouched(self):
        rec = log_experience(self.home, "a1", "t", "success", 0.9)
        record_feedback(self.home, "a1", -0.5, experience_id=rec["id"])
        record_feedback(self.home, "a1", 0.1)  # latest experience
        rows = read_experiences(self.home, "a1")
        self.assertEqual(rows[0]["feedback"], 0.1)
        raw = read_experiences(self.home, "a1", apply_feedback=False)
        self.assertEqual(raw[0]["feedback"], 0.9)  # append-only original
        with self.assertRaises(LearnCoreError):
            record_feedback(self.home, "ghost", 0.5)

    # --- lessons ----------------------------------------------------------
    def test_lesson_extraction_shape_and_skip_success(self):
        self.log_many("a1", [-0.9, 0.9])
        out = extract_lessons(self.home, "a1")
        self.assertEqual(len(out["created"]), 1)
        lesson = out["created"][0]
        for key in ("id", "title", "broke", "fix", "guardrail", "agent",
                    "source_experience_ids"):
            self.assertIn(key, lesson)
        # Re-extract: already sourced, nothing new.
        out2 = extract_lessons(self.home, "a1")
        self.assertEqual(len(out2["created"]), 0)
        self.assertEqual(out2["skipped_already_sourced"], 1)

    def test_lesson_dedupe_merges_sources(self):
        log_experience(self.home, "a1", "answer refund question", "fail",
                       -0.8, notes="wrong refund window",
                       timestamp="2026-01-01T00:00:00+00:00")
        log_experience(self.home, "a1", "answer refund question", "fail",
                       -0.7, notes="wrong refund window again",
                       timestamp="2026-01-02T00:00:00+00:00")
        out = extract_lessons(self.home, "a1")
        self.assertEqual(len(out["created"]), 1)
        self.assertEqual(len(out["merged_into_existing"]), 1)
        lessons = read_lessons(self.home, "a1")
        self.assertEqual(len(lessons), 1)
        self.assertEqual(len(lessons[0]["source_experience_ids"]), 2)

    def test_add_lesson_manual_dedupe(self):
        _, created = add_lesson(self.home, "a1", "Check dates",
                                "used stale date", "verify", "assert fresh")
        _, created2 = add_lesson(self.home, "a1", "Check dates",
                                 "used stale date", "verify", "assert fresh")
        self.assertTrue(created)
        self.assertFalse(created2)

    # --- adaptation -------------------------------------------------------
    def test_adapt_formula_clamp_and_audit(self):
        define_param(self.home, "a1", "depth", 0.95, 0.0, 1.0, 0.2)
        self.log_many("a1", [1.0, 1.0])
        out = adapt(self.home, "a1", window=2)
        change = out["changes"][0]
        self.assertEqual(change["new"], 1.0)  # 0.95+0.2 clamped
        self.assertTrue(change["clamped"])
        self.assertEqual(read_params(self.home, "a1")
                         ["params"]["depth"]["value"], 1.0)
        audit = read_audit(self.home, "a1")
        self.assertEqual(len(audit), 1)
        self.assertIn("reason", audit[0])

    def test_adapt_negative_feedback_and_direction(self):
        define_param(self.home, "a1", "verbosity", 0.5, 0.0, 1.0, 0.2,
                     direction=-1)
        define_param(self.home, "a1", "cite_weight", 0.5, 0.0, 1.0, 0.2,
                     kind="rule")
        self.log_many("a1", [-1.0])
        out = adapt(self.home, "a1")
        by_name = {c["name"]: c for c in out["changes"]}
        self.assertAlmostEqual(by_name["verbosity"]["new"], 0.7)
        self.assertAlmostEqual(by_name["cite_weight"]["new"], 0.3)
        self.assertAlmostEqual(read_params(self.home, "a1")
                               ["rules"]["cite_weight"]["weight"], 0.3)

    def test_adapt_no_params_or_no_experiences(self):
        self.assertEqual(adapt(self.home, "a1")["status"],
                         "no_params_defined")
        define_param(self.home, "a1", "x", 0.5, 0, 1, 0.1)
        self.assertEqual(adapt(self.home, "a1")["status"], "no_experiences")

    def test_define_param_validation(self):
        with self.assertRaises(LearnCoreError):
            define_param(self.home, "a1", "x", 2.0, 0, 1, 0.1)  # out of bounds
        with self.assertRaises(LearnCoreError):
            define_param(self.home, "a1", "x", 0.5, 1, 0, 0.1)  # min > max
        with self.assertRaises(LearnCoreError):
            define_param(self.home, "a1", "x", 0.5, 0, 1, 0)    # step 0

    # --- drift --------------------------------------------------------------
    def test_drift_degradation_and_improvement(self):
        self.log_many("bad", [0.9] * 5 + [-0.9] * 5)
        drift = detect_drift(self.home, "bad", window=5)
        self.assertEqual(drift["status"], "degradation")
        self.assertTrue(drift["flagged"])
        self.assertAlmostEqual(drift["delta_feedback"], -1.8)
        self.log_many("good", [-0.9] * 5 + [0.9] * 5)
        self.assertEqual(detect_drift(self.home, "good", window=5)["status"],
                         "improvement")

    def test_drift_stable_and_insufficient(self):
        self.log_many("a1", [0.5] * 10)
        self.assertEqual(detect_drift(self.home, "a1", window=5)["status"],
                         "stable")
        self.log_many("tiny", [0.5, 0.5])
        drift = detect_drift(self.home, "tiny", window=5)
        self.assertEqual(drift["status"], "insufficient_data")
        self.assertIsNone(drift["delta_feedback"])

    # --- report -------------------------------------------------------------
    def test_training_report_before_after(self):
        self.log_many("a1", [-1.0, -1.0, 1.0, 1.0])
        define_param(self.home, "a1", "x", 0.5, 0, 1, 0.1)
        adapt(self.home, "a1", window=2)
        extract_lessons(self.home, "a1")
        report = training_report(self.home, "a1")
        self.assertEqual(report["before"]["success_rate"], 0.0)
        self.assertEqual(report["after"]["success_rate"], 1.0)
        self.assertEqual(report["delta"]["mean_feedback"], 2.0)
        self.assertGreaterEqual(report["lessons_total"], 1)
        self.assertEqual(report["params_changed"], 1)
        self.assertIn("no control", report["caveat"])

    # --- curriculum -----------------------------------------------------------
    def test_curriculum_spaced_repetition(self):
        task = add_task(self.home, "a1", "quiz", suite="demo",
                        due="2026-01-01T00:00:00+00:00")
        self.assertEqual(len(due_tasks(self.home, "a1",
                                       as_of="2026-01-02T00:00:00+00:00")), 1)
        done = complete_task(self.home, "a1", task["id"], "success",
                             completed_at="2026-01-02T00:00:00+00:00")
        self.assertEqual(done["interval_days"], 2.0)
        self.assertTrue(done["due"].startswith("2026-01-04"))
        done = complete_task(self.home, "a1", task["id"], "fail",
                             completed_at="2026-01-04T00:00:00+00:00")
        self.assertEqual(done["interval_days"], 1.0)
        self.assertEqual(done["repetitions"], 2)
        # Idempotent re-add.
        self.assertEqual(add_task(self.home, "a1", "quiz", suite="demo")["id"],
                         task["id"])

    # --- fleet ------------------------------------------------------------------
    def test_fleet_register_and_status(self):
        register_agent(self.home, "a1", "/tmp/a1")
        register_agent(self.home, "a1", "/tmp/a1-v2")  # update, not dup
        self.log_many("a1", [0.9] * 5 + [-0.9] * 5)
        self.log_many("unregistered", [0.5])
        status = fleet_status(self.home)
        self.assertEqual(status["agent_count"], 2)
        a1 = next(a for a in status["agents"] if a["name"] == "a1")
        self.assertEqual(a1["path"], "/tmp/a1-v2")
        self.assertEqual(a1["experiences"], 10)
        self.assertEqual(status["totals"]["flagged_drift"], ["a1"])

    # --- CLI + demo + tools -----------------------------------------------------
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli_main(["--home", self.home, *argv])
        return code, out.getvalue(), err.getvalue()

    def test_cli_end_to_end(self):
        code, out, _ = self.run_cli("fleet", "--register", "a1",
                                    "--path", "/tmp/a1")
        self.assertEqual(code, 0)
        code, out, _ = self.run_cli("log", "a1", "do thing", "--outcome",
                                    "fail", "--feedback", "-0.8",
                                    "--metric", "latency_s=2.5")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["metrics"]["latency_s"], 2.5)
        code, out, _ = self.run_cli("feedback", "a1", "--score", "-0.4")
        self.assertEqual(code, 0)
        code, out, _ = self.run_cli("lessons", "a1", "--extract")
        self.assertEqual(len(json.loads(out)["created"]), 1)
        code, out, _ = self.run_cli(
            "adapt", "a1", "--define", "depth=0.5:0:1:0.2",
            "--define-rule", "cite=0.5:0:1:0.1")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "adapted")
        code, out, _ = self.run_cli("drift", "a1")
        self.assertEqual(json.loads(out)["status"], "insufficient_data")
        code, out, _ = self.run_cli("report", "a1")
        self.assertIn("Training report: a1", out)
        code, out, _ = self.run_cli("curriculum", "a1", "--add", "quiz",
                                    "--suite", "demo")
        task_id = json.loads(out)["id"]
        code, out, _ = self.run_cli("curriculum", "a1", "--complete",
                                    task_id, "--outcome", "success")
        self.assertEqual(json.loads(out)["interval_days"], 2.0)
        code, out, _ = self.run_cli("fleet")
        self.assertEqual(json.loads(out)["agent_count"], 1)

    def test_cli_error_exit_code(self):
        code, _, err = self.run_cli("log", "a1", "t", "--outcome", "success",
                                    "--feedback", "5")
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_demo_synthetic_adaptation_drift_lessons(self):
        demo = run_demo()
        self.assertIn("SYNTHETIC", demo["data_label"])
        support = demo["support_agent"]
        changes = {c["name"]: c
                   for c in support["adaptation"]["changes"]}
        self.assertEqual(changes["cite_sources_weight"]["new"], 1.0)
        self.assertTrue(changes["cite_sources_weight"]["clamped"])
        self.assertLess(changes["verbosity"]["new"], 0.5)
        self.assertEqual(support["lessons_extracted"]["created"], 1)
        self.assertEqual(
            support["lessons_extracted"]["merged_into_existing"], 1)
        self.assertEqual(demo["research_agent"]["drift"]["status"],
                         "degradation")
        report = support["report"]
        self.assertLess(report["before"]["mean_feedback"],
                        report["after"]["mean_feedback"])
        self.assertEqual(demo["fleet"]["agent_count"], 2)

    def test_langchain_tools_plain_functions(self):
        names = {getattr(t, "name", getattr(t, "__name__", "")) for t in TOOLS}
        self.assertIn("log_experience", names)
        self.assertIn("adapt_agent", names)
        # Plain-function path (no langchain_core in this env expected);
        # if wrapped, .invoke is the LangChain interface.
        from learncore import langchain_tools as lt
        fn = lt.log_experience
        if hasattr(fn, "invoke"):
            out = fn.invoke({"agent": "a1", "task": "t", "outcome": "success",
                             "feedback": 0.5, "home": self.home})
        else:
            out = fn("a1", "t", "success", 0.5, home=self.home)
        self.assertEqual(json.loads(out)["agent"], "a1")


if __name__ == "__main__":
    unittest.main()
