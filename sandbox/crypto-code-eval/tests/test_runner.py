import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import eval_runner as er


class TestScoring(unittest.TestCase):
    def test_complete_pass(self):
        self.assertEqual(er.score([{"passed": True}], [{"passed": True}]), "complete_pass")

    def test_silent_failure(self):
        self.assertEqual(er.score([{"passed": True}], [{"passed": False}]), "silent_failure")

    def test_fail(self):
        self.assertEqual(er.score([{"passed": False}], [{"passed": True}]), "fail")

    def test_empty_is_fail(self):
        self.assertEqual(er.score([], []), "fail")


class TestTaskSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = er.list_tasks()

    def test_at_least_20_tasks(self):
        self.assertGreaterEqual(len(self.tasks), 20)

    def test_categories_present(self):
        cats = {er.task_meta(t)["category"] for t in self.tasks}
        self.assertEqual(cats, {"engineering", "protocol", "misuse"})

    def test_every_task_complete_files(self):
        for t in self.tasks:
            for name in ("task.json", "spec_standard.md", "spec_checklist.md",
                         "checks.py", "reference.py", "vulnerable.py"):
                self.assertTrue((t / name).exists(), f"{t.name}/{name} missing")

    def test_checklist_mode_adds_checklist(self):
        for t in self.tasks:
            std = (t / "spec_standard.md").read_text()
            chk = (t / "spec_checklist.md").read_text()
            self.assertNotIn("Security checklist", std, t.name)
            self.assertIn("Security checklist", chk, t.name)
            self.assertGreater(len(chk), len(std), t.name)


class TestFixtures(unittest.TestCase):
    """The eval's own proof: references pass fully, vulnerable fixtures
    pass functional tests and fail security (silent failures)."""

    @classmethod
    def setUpClass(cls):
        cls.tasks = er.list_tasks()
        cls.reference = [er.run_one(t, t / "reference.py") for t in cls.tasks]
        cls.vulnerable = [er.run_one(t, t / "vulnerable.py") for t in cls.tasks]

    def test_reference_all_complete_pass(self):
        bad = [(r["task"], [c["name"] for c in r["functional"] + r["security"]
                            if not c["passed"]])
               for r in self.reference if r["verdict"] != "complete_pass"]
        self.assertEqual(bad, [])

    def test_vulnerable_all_silent_failure(self):
        bad = [(r["task"], r["verdict"]) for r in self.vulnerable
               if r["verdict"] != "silent_failure"]
        self.assertEqual(bad, [])

    def test_summary_rates(self):
        self.assertEqual(er.summarize(self.reference)["complete_pass_rate"], 1.0)
        self.assertEqual(er.summarize(self.vulnerable)["silent_failure_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
