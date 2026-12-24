import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from secaware.analytics import (campaign_tracker, content_calendar,
                                department_risk_trend, policy_tracking,
                                training_tracking)
from secaware.cli import main
from secaware.ingest import IngestError, load_dataset, mask_person
from secaware.report import analyze, render_markdown

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 15)

BUNDLE = {
    "synthetic": True, "as_of": "2026-12-15",
    "campaigns": [
        {"campaign_id": "C1", "date": "2026-09-15", "sent": 100,
         "opened": 60, "clicked": 20, "reported": 10,
         "departments": [
             {"department": "Ops", "sent": 50, "clicked": 15, "reported": 5},
             {"department": "Eng", "sent": 50, "clicked": 5, "reported": 5}],
         "participants": [
             {"person_id": "alice@example.invalid", "department": "Ops",
              "clicked": True, "reported": False},
             {"person_id": "bob@example.invalid", "department": "Eng",
              "clicked": False, "reported": True}]},
        {"campaign_id": "C2", "date": "2026-11-15", "sent": 100,
         "opened": 50, "clicked": 10, "reported": 30,
         "departments": [
             {"department": "Ops", "sent": 50, "clicked": 8, "reported": 15},
             {"department": "Eng", "sent": 50, "clicked": 2, "reported": 15}],
         "participants": [
             {"person_id": "alice@example.invalid", "department": "Ops",
              "clicked": True, "reported": False},
             {"person_id": "bob@example.invalid", "department": "Eng",
              "clicked": False, "reported": True}]},
    ],
    "training": [
        {"person_id": "alice@example.invalid", "department": "Ops",
         "course": "Basics", "completed": True, "due_date": "2026-11-30"},
        {"person_id": "bob@example.invalid", "department": "Eng",
         "course": "Basics", "completed": False, "due_date": "2026-11-30"},
        {"person_id": "carol@example.invalid", "department": "Eng",
         "course": "Basics", "due_date": "2026-12-31"},
    ],
    "policies": [
        {"person_id": "alice@example.invalid", "department": "Ops",
         "policy": "AUP", "acknowledged": True, "due_date": "2026-11-30"},
        {"person_id": "bob@example.invalid", "department": "Eng",
         "policy": "AUP", "acknowledged": False, "due_date": "2026-11-30"},
    ],
    "calendar": [
        {"date": "2026-11-01", "topic": "Holiday scams", "channel": "intranet",
         "status": "planned"},
        {"date": "2026-12-20", "topic": "MFA", "channel": "talk",
         "status": "scheduled"},
        {"date": "2027-02-01", "topic": "Reporting", "channel": "intranet",
         "status": "scheduled"},
    ],
}


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def load_bundle(tmp, bundle=BUNDLE):
    return load_dataset(write(tmp, "b.json", json.dumps(bundle)))


class TestMaskingAndIngest(unittest.TestCase):
    def test_mask_person_email_and_id_stable_no_raw(self):
        m = mask_person("alice@example.invalid")
        self.assertTrue(m.startswith("a***@e***.invalid#"))
        self.assertNotIn("alice", m)
        self.assertEqual(m, mask_person("Alice@Example.Invalid"))
        self.assertNotIn("EMP12345", mask_person("EMP12345"))

    def test_synthetic_label_and_sections(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_bundle(t)
            self.assertTrue(ds["synthetic"])
            self.assertEqual(ds["as_of_in_file"], AS_OF)
            self.assertTrue(all(ds["present"].values()))

    def test_campaign_csv_and_missing_file(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "c.csv",
                         "# SYNTHETIC\ncampaign_id,date,sent,opened,"
                         "clicked,reported\nC1,2026-09-15,100,60,20,10\n")
            ds = load_dataset(path)
            self.assertTrue(ds["synthetic"])
            self.assertEqual(ds["campaigns"][0]["clicked"], 20)
            self.assertFalse(ds["present"]["training"])
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.json"))


class TestCampaigns(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_bundle(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_rates_hand_checked(self):
        c = campaign_tracker(self.ds)["campaigns"][0]["rates"]
        self.assertEqual(c["click_rate_pct"]["value"], 20.0)
        self.assertEqual(c["report_rate_pct"]["value"], 10.0)
        self.assertEqual(c["resilience_pct"]["value"], 33.33)  # 10/(20+10)
        overall = campaign_tracker(self.ds)["overall_rates"]
        self.assertEqual(overall["click_rate_pct"]["value"], 15.0)  # 30/200
        self.assertEqual(overall["report_rate_pct"]["value"], 20.0)

    def test_repeat_clicker_masked(self):
        rep = campaign_tracker(self.ds)["repeat_clickers"]
        self.assertEqual(rep["flagged_count"], 1)
        self.assertEqual(rep["flagged"][0]["click_campaigns"], 2)
        self.assertNotIn("alice", json.dumps(rep))
        self.assertIn("a***@e***.invalid#",
                      rep["flagged"][0]["person_masked"])

    def test_missing_counts_and_participants_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_bundle(t, {"campaigns": [
                {"campaign_id": "X", "sent": 0, "clicked": 5}]})
            out = campaign_tracker(ds)
            rates = out["campaigns"][0]["rates"]
            self.assertFalse(rates["click_rate_pct"]["available"])  # sent 0
            self.assertFalse(rates["report_rate_pct"]["available"])
            self.assertFalse(out["repeat_clickers"]["available"])
            self.assertTrue(out["campaigns"][0]["warnings"])  # clicked>sent

    def test_no_campaigns_section_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_bundle(t, {"training": []})
            self.assertFalse(campaign_tracker(ds)["available"])


class TestTrainingPolicyCalendarRisk(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_bundle(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_training_rate_unknown_excluded_overdue_masked(self):
        tr = training_tracking(self.ds, AS_OF)
        self.assertEqual(tr["completion_rate_pct"]["value"], 50.0)  # 1/2 known
        self.assertEqual(tr["unknown_status"], 1)
        self.assertEqual(tr["overdue_count"], 1)
        self.assertEqual(tr["overdue"][0]["days_overdue"], 15)
        self.assertNotIn("bob@", json.dumps(tr))

    def test_policy_rate_and_missing_section(self):
        pol = policy_tracking(self.ds, AS_OF)
        self.assertEqual(pol["completion_rate_pct"]["value"], 50.0)
        with tempfile.TemporaryDirectory() as t:
            ds = load_bundle(t, {"campaigns": []})
            self.assertFalse(policy_tracking(ds, AS_OF)["available"])
            self.assertFalse(training_tracking(ds, AS_OF)["available"])

    def test_calendar_upcoming_overdue_gap(self):
        cal = content_calendar(self.ds, AS_OF)
        self.assertEqual(cal["next_upcoming"]["topic"], "MFA")
        self.assertEqual(len(cal["overdue_planned"]), 1)
        self.assertEqual(cal["gap_months"], ["2027-01"])

    def test_department_risk_trend_improving(self):
        risk = department_risk_trend(self.ds, AS_OF)
        ops = [d for d in risk["departments"]
               if d["department"] == "Ops"][0]
        # Sep: 30-10=20pp; Nov: 16-30=-14pp; delta -34 improving
        self.assertEqual(ops["points"][0]["risk_index_pp"], 20.0)
        self.assertEqual(ops["trend"]["risk_index_delta_pp"], -34.0)
        self.assertEqual(ops["trend"]["direction"], "improving")

    def test_risk_unavailable_without_department_data(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_bundle(t, {"campaigns": [
                {"campaign_id": "C", "date": "2026-09-01", "sent": 10,
                 "clicked": 1, "reported": 2}]})
            self.assertFalse(department_risk_trend(ds, AS_OF)["available"])


class TestReportCliDemoTools(unittest.TestCase):
    def test_report_masked_synthetic_boundary(self):
        with tempfile.TemporaryDirectory() as t:
            md = render_markdown(analyze(load_bundle(t)))
            self.assertIn("SYNTHETIC SAMPLE DATA", md)
            self.assertIn("No sending, no lure creation", md)
            self.assertIn("a***@e***.invalid#", md)
            self.assertNotIn("alice@example", md)
            self.assertNotIn("bob@example", md)
            json.dumps(analyze(load_bundle(t)), default=str)

    def test_cli_subcommands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "b.json", json.dumps(BUNDLE))
            for cmd in ("analyze", "campaigns", "training", "policies",
                        "calendar", "risk"):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main([cmd, path]), 0, cmd)
                json.loads(out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["report", path]), 0)
            self.assertIn("# Security awareness report", out.getvalue())
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["campaigns", "/nope/missing.json"]), 2)
            self.assertIn("error:", err.getvalue())

    def test_demo_synthetic_numbers(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["campaigns"][0]["rates"]
                         ["click_rate_pct"]["value"], 27.5)
        self.assertEqual(demo["campaigns"][-1]["rates"]
                         ["click_rate_pct"]["value"], 15.0)
        self.assertEqual(demo["repeat_clickers"]["flagged_count"], 5)
        self.assertNotIn("person01@example", out.getvalue())

    def test_langchain_tools_and_prompt_boundary(self):
        from secaware import langchain_tools as lt
        self.assertEqual(len(lt.TOOLS), 4)
        self.assertIn("never send", lt.SYSTEM_PROMPT)
        self.assertIn("never\n  create lures", lt.SYSTEM_PROMPT)
        fn = lt.campaign_summary
        path = str(ROOT / "examples" / "synthetic_awareness.json")
        result = fn.invoke({"path": path}) if hasattr(fn, "invoke") \
            else fn(path)
        self.assertEqual(json.loads(result)["overall_rates"]
                         ["click_rate_pct"]["value"], 21.67)


if __name__ == "__main__":
    unittest.main()
