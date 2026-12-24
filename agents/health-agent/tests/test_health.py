import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from health.cli import main
from health.records import (adherence_report, appointment_report,
    coverage_summary, document_inventory, lab_trends, load_json,
    mask_email, mask_member_id, mask_phone, mask_text,
    provider_directory, records_summary, summary_report)
ROOT = Path(__file__).resolve().parent.parent
DATA = load_json(ROOT / "examples" / "synthetic_records.json")
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf): code = main(args)
    return code, buf.getvalue()

class TestMasking(unittest.TestCase):
    def test_mask_member_id(self):
        self.assertEqual(mask_member_id("SYN-123456789"), "***6789")
        self.assertEqual(mask_member_id("AB12"), "***")
        self.assertIsNone(mask_member_id(None))
    def test_mask_phone_and_email(self):
        self.assertEqual(mask_phone("555-010-1234"), "***-***-1234")
        self.assertEqual(mask_email("dr.example.one@example.com"),
                         "d***@example.com")
        self.assertEqual(mask_email("not-an-email"), "***")
    def test_mask_text_embedded(self):
        out = mask_text("call 555-010-1234 or a.b@example.com")
        self.assertNotIn("555-010-1234", out)
        self.assertNotIn("a.b@example.com", out)
        self.assertIn("***-***-1234", out)

class TestRecords(unittest.TestCase):
    def test_register_counts_and_missing(self):
        r = records_summary(DATA)
        self.assertEqual(r["conditions"]["count"], 2)
        self.assertEqual(r["medications"]["count"], 3)
        self.assertEqual(r["allergies"]["missing_reaction"],
                         ["Example Substance Two"])
        self.assertIn("not medical advice", r["disclaimer"])
    def test_coverage_and_providers_masked(self):
        c = coverage_summary(DATA["coverage"])["plans"][0]
        self.assertEqual(c["member_id_masked"], "***6789")
        self.assertEqual(c["phone_masked"], "***-***-1234")
        p = provider_directory(DATA["providers"])["providers"][0]
        self.assertEqual(p["email_masked"], "d***@example.com")
        blob = json.dumps(summary_report(DATA, as_of="2026-01-15"))
        self.assertNotIn("SYN-123456789", blob)
        self.assertNotIn("555-010-1234", blob)
        self.assertNotIn("dr.example.one@example.com", blob)
    def test_documents(self):
        d = document_inventory(DATA["documents"])
        self.assertEqual(d["document_count"], 3)
        self.assertEqual(d["by_type"]["lab_report"], 1)
        self.assertEqual(d["missing_location"], ["Synthetic visit summary"])
        self.assertEqual(d["missing_date"], ["Synthetic visit summary"])

class TestAppointmentsAdherenceLabs(unittest.TestCase):
    def test_appointments_reminders_overdue(self):
        r = appointment_report(DATA["appointments"], as_of="2026-01-15",
                               within_days=30)
        self.assertEqual([x["id"] for x in r["reminders_upcoming"]],
                         ["SYN-A1", "SYN-A2"])  # 5d and 26d; A3 is 45d out
        self.assertEqual(r["reminders_upcoming"][0]["days_until"], 5)
        self.assertEqual([x["id"] for x in r["overdue_scheduled_past"]],
                         ["SYN-A4"])
        self.assertEqual(r["missing_date"], ["SYN-A6"])
    def test_adherence_numbers(self):
        r = adherence_report(DATA["medications"], DATA["adherence_log"],
                             start="2026-01-01", end="2026-01-07")
        self.assertEqual(r["scheduled_doses_total"], 21)   # 14 + 7
        self.assertEqual(r["taken_logged_total"], 18)
        self.assertEqual(r["missed_logged_total"], 1)
        self.assertEqual(r["unrecorded_doses_total"], 2)
        self.assertEqual(r["adherence_pct"], 85.7)
        self.assertEqual(r["adherence_covers"], "2 of 3 medications")
        self.assertEqual(r["unavailable_no_schedule"],
                         ["Example Medication C"])
    def test_adherence_unavailable_and_bad_period(self):
        r = adherence_report(DATA["medications"], [])
        self.assertFalse(r["available"])
        with self.assertRaises(ValueError):
            adherence_report([], [], start="2026-01-07", end="2026-01-01")
    def test_lab_trends_flags_only(self):
        r = lab_trends(DATA["labs"])
        a = [t for t in r["tests"] if t["test"] == "Example Test A"][0]
        self.assertEqual([x["flag"] for x in a["results"]],
            ["within_user_supplied_range", "above_user_supplied_range",
             "within_user_supplied_range"])
        self.assertEqual(a["change_first_to_latest"], 20.0)
        self.assertEqual(a["change_pct"], 22.2)
        b = [t for t in r["tests"] if t["test"] == "Example Test B"][0]
        self.assertTrue(all(x["flag"] == "range_not_supplied"
                            for x in b["results"]))
        self.assertEqual(r["out_of_user_supplied_range_count"], 1)
        self.assertEqual(r["flag_covers"],
                         "3 of 5 results (rest had no user-supplied "
                         "range or value)")

class TestCliAndTools(unittest.TestCase):
    def test_cli_demo(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        adh = d["adherence_2026-01-01_to_2026-01-07"]
        self.assertEqual(adh["adherence_pct"], 85.7)
        appt = d["summary_as_of_2026-01-15"]["appointments"]
        self.assertEqual(appt["reminder_count"], 2)
        self.assertEqual(appt["overdue_count"], 1)
        self.assertNotIn("SYN-123456789", out)
    def test_cli_commands_and_error(self):
        path = str(ROOT / "examples" / "synthetic_records.json")
        for args in (["summary", path, "--as-of", "2026-01-15"],
                     ["appointments", path, "--as-of", "2026-01-15"],
                     ["adherence", path, "--start", "2026-01-01",
                      "--end", "2026-01-07"],
                     ["labs", path], ["documents", path],
                     ["providers", path]):
            code, out = run_cli(args); self.assertEqual(code, 0, args)
            self.assertIn("SYNTHETIC", json.loads(out)["data_label"])
        err = io.StringIO()
        with redirect_stderr(err): code = main(["labs", "/nope.json"])
        self.assertEqual(code, 2)
    def test_langchain_tools_plain(self):
        from health import langchain_tools as lt
        path = str(ROOT / "examples" / "synthetic_records.json")
        fn = lt.medication_adherence
        out = fn.invoke({"path": path, "start": "2026-01-01",
                         "end": "2026-01-07"}) if hasattr(fn, "invoke") \
            else fn(path, "2026-01-01", "2026-01-07")
        self.assertEqual(json.loads(out)["adherence_pct"], 85.7)
        self.assertIn("NEVER give medical advice", lt.SYSTEM_PROMPT)
        self.assertIn("approval", lt.SYSTEM_PROMPT)
if __name__ == "__main__": unittest.main()
