import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from grants.core import (tracker_summary, deadline_alerts, eligibility_score,
                         application_pack, submission_log)
from grants.cli import demo, main
from grants.langchain_tools import TOOLS, SYSTEM_PROMPT

OPPS = [{"funder": "A", "amount": 10000, "deadline": "2027-01-15", "status": "drafting"},
        {"funder": "B", "amount": 5000, "deadline": "2026-12-20", "status": "researching"},
        {"funder": "C", "deadline": "2026-12-01", "status": "submitted"}]

class TestGrants(unittest.TestCase):
    def test_tracker(self):
        t = tracker_summary(OPPS)
        self.assertEqual(t["opportunity_count"], 3)
        self.assertEqual(t["total_amount_tracked"], 15000.0)
        self.assertEqual(t["by_status"]["drafting"], 1)
    def test_tracker_issues(self):
        t = tracker_summary([{"deadline": "2027-01-01"},
                             {"funder": "X", "deadline": "2027-01-01", "status": "bogus"}])
        self.assertEqual(len(t["issues"]), 2)
        self.assertFalse(t["total_amount_tracked"]["available"])
    def test_deadline_alerts(self):
        r = deadline_alerts(OPPS, today="2026-12-24", warn_days=30)
        self.assertEqual(r["overdue"], 1); self.assertEqual(r["due_soon"], 1)
        self.assertEqual(r["alerts"][0]["funder"], "B")
        self.assertEqual(r["alerts"][0]["days_until"], -4)
    def test_deadline_excludes_submitted(self):
        r = deadline_alerts(OPPS, today="2026-12-24")
        self.assertNotIn("C", [a["funder"] for a in r["alerts"]])
    def test_eligibility(self):
        r = eligibility_score([{"name": "a", "met": True},
                               {"name": "b", "met": False},
                               {"name": "c", "met": None}])
        self.assertAlmostEqual(r["pct_met"], 33.33)
        self.assertEqual([g["state"] for g in r["gaps"]], ["not_met", "unknown"])
        with self.assertRaises(ValueError): eligibility_score([])
    def test_pack(self):
        r = application_pack(["form", "budget", "tax"], ["form", "budget", "extra"])
        self.assertEqual(r["missing"], ["tax"]); self.assertFalse(r["ready_to_submit"])
        self.assertAlmostEqual(r["completeness_pct"], 66.67)
        self.assertTrue(application_pack(["form"], ["form"])["ready_to_submit"])
    def test_submission_log(self):
        r = submission_log([{"funder": "A", "submitted_on": "2026-11-01",
                             "amount_requested": 7500, "confirmation": "X1"},
                            {"funder": "B", "submitted_on": "2026-12-01"}])
        self.assertEqual(r["total_requested"], 7500.0)
        self.assertFalse(r["submissions"][1]["confirmation"]["available"])
    def test_submission_issues(self):
        r = submission_log([{"funder": "A"}])
        self.assertEqual(r["count"], 0); self.assertEqual(len(r["issues"]), 1)
    def test_demo_synthetic(self):
        d = demo(); self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["tracker"]["total_amount_tracked"], 40000.0)
        self.assertEqual(d["deadlines"]["overdue"], 1)
        self.assertEqual(d["pack"]["missing"], ["tax_return"])
    def test_cli_and_tools(self):
        self.assertEqual(len(TOOLS), 3)
        self.assertIn("No auto-submit", SYSTEM_PROMPT)
        out = subprocess.run([sys.executable, "-m", "grants", "demo"],
            capture_output=True, text=True,
            cwd=Path(__file__).resolve().parent.parent)
        self.assertEqual(out.returncode, 0)
        self.assertTrue(json.loads(out.stdout)["demo"])

if __name__ == "__main__": unittest.main()
