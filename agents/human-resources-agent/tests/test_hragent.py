import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hragent.analytics import analytics
from hragent.cli import main
from hragent.directory import directory
from hragent.ingest import IngestError, load_hr, mask_email, mask_phone
from hragent.onboarding import onboarding
from hragent.policies import policies
from hragent.pto import business_days, pto
from hragent.report import analyze, render_markdown
from hragent.reviews import reviews
from hragent.training import training

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 1)

FIXTURE = {
    "synthetic": True,
    "employees": [
        {"employee_id": "E1", "name": "Ann A", "email": "ann@example.com",
         "phone": "713-555-0101", "department": "Engineering",
         "title": "Engineer", "start_date": "2024-01-01",
         "status": "active", "pto_balance_days": 10},
        {"employee_id": "E2", "name": "Bob B", "email": "bob@example.com",
         "phone": "713-555-0102", "department": "Engineering",
         "title": "Engineer", "start_date": "2026-11-16",
         "status": "active", "pto_balance_days": 1},
        {"employee_id": "E3", "name": "Cat C", "department": "Sales",
         "start_date": "2023-01-01", "end_date": "2026-06-01",
         "status": "terminated"},
        {"employee_id": "E4", "name": "Dan D", "department": "Sales",
         "start_date": "2025-01-01", "status": "active",
         "pto_balance_days": 5},
    ],
    "pto_requests": [
        {"request_id": "P1", "employee_id": "E1",
         "start_date": "2026-12-21", "end_date": "2026-12-25",
         "status": "approved"},
        {"request_id": "P2", "employee_id": "E2",
         "start_date": "2026-12-23", "end_date": "2026-12-24",
         "days": 5, "status": "pending"},
    ],
    "reviews": [
        {"employee_id": "E1", "cycle": "2026-H2", "due_date": "2026-11-20",
         "completed_date": "2026-11-15", "rating": 4},
        {"employee_id": "E4", "cycle": "2026-H2", "due_date": "2026-11-20",
         "rating": None},
    ],
    "training": [
        {"employee_id": "E1", "course": "OSHA 10",
         "expiry_date": "2026-10-01"},
        {"employee_id": "E4", "course": "First Aid",
         "expiry_date": "2026-12-20"},
        {"employee_id": "E2", "course": "Privacy", "expiry_date": None},
    ],
    "onboarding_tasks": [
        {"employee_id": "E2", "task": "IT setup", "due_date": "2026-11-18",
         "completed_date": "2026-11-18"},
        {"employee_id": "E2", "task": "Safety", "due_date": "2026-11-23"},
    ],
    "policies": [{"policy_id": "POL-1", "name": "Code of Conduct",
                  "version": "3"}],
    "policy_acknowledgments": [
        {"employee_id": "E1", "policy_id": "POL-1",
         "acknowledged_date": "2026-09-01"}],
}


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


class HRTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = write(self.tmp.name, "hr.json", json.dumps(FIXTURE))
        self.data = load_hr(self.path)

    def tearDown(self):
        self.tmp.cleanup()


class TestIngest(HRTestCase):
    def test_coverage_and_synthetic_label(self):
        cov = self.data.coverage()
        self.assertTrue(cov["synthetic_sample"])
        self.assertEqual(cov["sections_present"]["employees"], 4)
        self.assertEqual(cov["sections_missing"], [])

    def test_employees_csv_aliases_and_missing_sections(self):
        csv_text = ("# SYNTHETIC SAMPLE\nEmp ID,Full Name,Dept,Hire Date,"
                    "Work Email\nE9,Zed Z,Ops,2025-05-01,zed@example.com\n")
        data = load_hr(write(self.tmp.name, "e.csv", csv_text))
        self.assertTrue(data.synthetic)
        self.assertEqual(data.employees()[0]["department"], "Ops")
        self.assertIn("pto_requests", data.coverage()["sections_missing"])
        # Missing section -> unavailable, never invented.
        self.assertFalse(reviews(data, AS_OF)["available"])
        self.assertFalse(pto(data, AS_OF)["requests"]["available"])
        self.assertFalse(pto(data, AS_OF)["balances"]["available"])

    def test_bad_inputs(self):
        with self.assertRaises(IngestError):
            load_hr(str(Path(self.tmp.name) / "missing.json"))
        with self.assertRaises(IngestError):
            load_hr(write(self.tmp.name, "x.json", '{"nope": []}'))
        with self.assertRaises(IngestError):
            load_hr(write(self.tmp.name, "x.txt", "hi"))


class TestDirectory(HRTestCase):
    def test_pii_masked_everywhere(self):
        out = directory(self.data, include_terminated=True)
        blob = json.dumps(out)
        self.assertNotIn("ann@example.com", blob)
        self.assertNotIn("713-555-0101", blob)
        self.assertIn("a***@example.com", blob)
        self.assertIn("***-***-0101", blob)
        self.assertEqual(mask_email("x@y.com"), "x***@y.com")
        self.assertEqual(mask_phone("123"), "***")

    def test_filters_exclude_terminated_by_default(self):
        self.assertEqual(directory(self.data)["count"], 3)
        self.assertEqual(directory(self.data, department="sales")["count"], 1)
        self.assertEqual(directory(self.data, search="ann")["count"], 1)


class TestSections(HRTestCase):
    def test_onboarding_overdue(self):
        out = onboarding(self.data, AS_OF)
        self.assertEqual(out["tasks_total"], 2)
        self.assertEqual(out["overall_completion_pct"], 50.0)
        self.assertEqual(out["overdue_count"], 1)
        self.assertEqual(out["overdue"][0]["task"], "Safety")
        self.assertEqual(out["overdue"][0]["days_overdue"], 8)

    def test_pto_conflicts_balance_and_business_days(self):
        # 2026-12-21 is a Monday; Mon-Fri inclusive = 5.
        self.assertEqual(business_days(date(2026, 12, 21),
                                       date(2026, 12, 25)), 5)
        out = pto(self.data, AS_OF)
        self.assertEqual(out["balances"]["avg_balance_days"], 5.33)
        self.assertEqual(len(out["balances"]["low_balance"]), 1)  # E2: 1d
        req = out["requests"]
        self.assertEqual(req["by_status"], {"approved": 1, "pending": 1})
        self.assertEqual(len(req["conflicts"]), 1)
        self.assertEqual(req["conflicts"][0]["kind"],
                         "same_department_overlap")
        self.assertEqual(len(req["exceeds_known_balance"]), 1)  # P2: 5 > 1

    def test_reviews_cycle(self):
        cyc = reviews(self.data, AS_OF)["cycles"]["2026-H2"]
        self.assertEqual(cyc["completion_pct"], 50.0)
        self.assertEqual(cyc["overdue_count"], 1)
        self.assertEqual(cyc["ratings_distribution"], {"4": 1})
        self.assertEqual(cyc["avg_numeric_rating"], 4.0)

    def test_training_expiry(self):
        out = training(self.data, AS_OF, expiring_within_days=60)
        self.assertEqual(out["expired_count"], 1)
        self.assertEqual(out["expiring_soon_count"], 1)
        self.assertEqual(out["no_expiry_date_recorded"], 1)

    def test_policies_ack_rate(self):
        pol = policies(self.data)["policies"][0]
        self.assertEqual(pol["active_employees"], 3)
        self.assertEqual(pol["acknowledged"], 1)
        self.assertEqual(pol["acknowledgment_pct"], 33.3)
        self.assertEqual(pol["missing_count"], 2)

    def test_analytics_turnover_math(self):
        out = analytics(self.data, AS_OF)
        self.assertEqual(out["headcount_active"], 3)
        self.assertEqual(out["terminations_trailing_12m"], 1)
        # Headcount 2025-12-01: E1,E3,E4 = 3; 2026-12-01: E1,E2,E4 = 3.
        # Turnover = 1 / ((3+3)/2) = 33.33%.
        self.assertEqual(out["turnover_trailing_12m"]["value_pct"], 33.33)
        self.assertEqual(len(out["headcount_trend_12m"]), 12)


class TestReportAndCli(HRTestCase):
    def test_report_markdown_masked_and_labeled(self):
        md = render_markdown(analyze(self.data, AS_OF))
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertNotIn("ann@example.com", md)
        self.assertIn("Not legal", md)

    def run_cli(self, argv):
        buf, err = io.StringIO(), io.StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            code = main(argv)
        return code, buf.getvalue(), err.getvalue()

    def test_cli_commands_and_exit_codes(self):
        for cmd in ("analyze", "directory", "onboarding", "pto", "reviews",
                    "training", "analytics", "policies"):
            code, out, _ = self.run_cli([cmd, self.path, "--as-of",
                                         "2026-12-01"])
            self.assertEqual(code, 0, cmd)
            json.loads(out)
        code, out, _ = self.run_cli(["report", self.path, "--as-of",
                                     "2026-12-01"])
        self.assertEqual(code, 0)
        self.assertIn("# Human Resources report", out)
        code, _, err = self.run_cli(["analyze", "/nope.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        code, _, _ = self.run_cli(["analyze", self.path, "--as-of", "junk"])
        self.assertEqual(code, 2)

    def test_demo_on_synthetic_examples(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertTrue(demo["demo"])
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["analytics"]["headcount_active"], 24)
        self.assertNotIn("@example.com\"",
                         json.dumps(demo["directory_summary"]))

    def test_langchain_tools_plain_functions(self):
        from hragent import langchain_tools as lt
        out = json.loads(lt.analyze_hr(self.path, "2026-12-01")
                         if callable(getattr(lt.analyze_hr, "__call__", None))
                         and not hasattr(lt.analyze_hr, "invoke")
                         else lt.analyze_hr.invoke(
                             {"path": self.path, "as_of": "2026-12-01"}))
        self.assertEqual(out["analytics"]["headcount_active"], 3)
        self.assertIn("not legal", lt.SYSTEM_PROMPT.lower())
        self.assertEqual(len(lt.TOOLS), 5)


if __name__ == "__main__":
    unittest.main()
