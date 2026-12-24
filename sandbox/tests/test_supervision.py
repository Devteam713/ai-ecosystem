import datetime
import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from supervision.cycle import feedback_from, select_shard, rollup  # noqa: E402


def agent(name):
    return SimpleNamespace(name=name)


class TestFeedback(unittest.TestCase):
    def test_all_pass(self):
        fb, outcome = feedback_from([{"status": "pass"}] * 4)
        self.assertEqual((fb, outcome), (1.0, "success"))

    def test_na_excluded_not_counted(self):
        fb, outcome = feedback_from(
            [{"status": "pass"}, {"status": "not_applicable"}] * 3)
        self.assertEqual((fb, outcome), (1.0, "success"))

    def test_majority_fail(self):
        fb, outcome = feedback_from(
            [{"status": "fail"}, {"status": "fail"}, {"status": "pass"}])
        self.assertEqual(outcome, "fail")
        self.assertLess(fb, 0)

    def test_no_evidence_is_zero_not_success(self):
        fb, outcome = feedback_from([{"status": "not_applicable"}])
        self.assertEqual((fb, outcome), (0.0, "partial"))


class TestShard(unittest.TestCase):
    def setUp(self):
        self.agents = [agent(f"a{i:02d}") for i in range(70)]

    def test_daily_is_one_seventh(self):
        picked = select_shard(self.agents, "daily", {},
                              today=datetime.date(2026, 12, 24))
        self.assertEqual(len(picked), 10)

    def test_prior_failures_always_retested(self):
        prior = {"a00": [{"status": "fail"}]}
        picked = {a.name for a in select_shard(
            self.agents, "daily", prior, today=datetime.date(2026, 12, 25))}
        self.assertIn("a00", picked)

    def test_weekly_is_full_fleet(self):
        self.assertEqual(
            len(select_shard(self.agents, "weekly", {})), 70)


class TestRollup(unittest.TestCase):
    def test_rollup_counts(self):
        rows = [{"team": "Red Team", "stale": False, "prior_fail": 0,
                 "mean_feedback": 1.0},
                {"team": "Red Team", "stale": True, "prior_fail": 2,
                 "mean_feedback": 0.0}]
        out = rollup(rows, "team")["Red Team"]
        self.assertEqual(out["agents"], 2)
        self.assertEqual(out["healthy"], 1)
        self.assertEqual(out["mean_feedback"], 0.5)


if __name__ == "__main__":
    unittest.main()
