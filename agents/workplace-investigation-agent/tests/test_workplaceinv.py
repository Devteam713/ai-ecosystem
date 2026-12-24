
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from workplaceinv.cli import main
from workplaceinv.ingest import load_rows
from workplaceinv.cases import case_register
from workplaceinv.interviews import interview_register
from workplaceinv.matrix import allegation_matrix, findings_draft
from workplaceinv.timeline import case_timeline
from workplaceinv.pii import mask_name, mask_text

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text); return str(p)

class TestWorkplace(unittest.TestCase):
    def test_cases_counts_age_overdue(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "c.csv",
                "# SYNTHETIC\ncase_id,title,category,status,opened_date,closed_date,priority,due_date\n"
                "C1,Alpha,safety,open,2026-01-01,,high,2026-01-10\n"
                "C2,Beta,payroll,closed,2026-01-01,2026-01-31,low,\n"
                "C3,Gamma,safety,open,,,low,\n"))
            r = case_register(ds)
            self.assertTrue(r["coverage"]["synthetic_sample"])
            self.assertEqual(r["by_status"], {"open": 2, "closed": 1})
            self.assertEqual(r["overdue_open_cases"], ["C1"])
            by = {c["case_id"]: c for c in r["cases"]}
            self.assertEqual(by["C2"]["age_days"]["value"], 30)
            self.assertFalse(by["C3"]["age_days"]["available"])
    def test_interviews_masked(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "i.csv",
                "interview_id,case_id,interviewee,role,interviewer,date,notes_summary,follow_up\n"
                "I1,C1,Jane Example,witness,Sam Sample,2026-01-05,call 555-010-1234 or jane@example.invalid,yes\n"))
            r = interview_register(ds)
            i = r["interviews"][0]
            self.assertEqual(i["interviewee_masked"], "J*** E***")
            self.assertNotIn("555-010-1234", i["notes_summary_masked"])
            self.assertNotIn("jane@example.invalid", i["notes_summary_masked"])
            self.assertEqual(r["follow_ups_due"], ["I1"])
    def test_mask_helpers(self):
        self.assertEqual(mask_name("Ada Lovelace"), "A*** L***")
        self.assertIsNone(mask_name(""))
        self.assertIn("[id masked]", mask_text("id 123-45-6789 here"))
    def test_matrix_determination_supplied_only(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "m.csv",
                "allegation_id,case_id,allegation,evidence_ref,evidence_type,stance,determination\n"
                "A1,C1,Claim one,EV1,document,supports,substantiated\n"
                "A2,C1,Claim two,EV2,document,supports,\n"
                "A3,C1,Claim three,,,,\n"))
            r = allegation_matrix(ds)
            by = {a["allegation_id"]: a for a in r["allegations"]}
            self.assertEqual(by["A1"]["determination"]["value"], "substantiated")
            # supports stance must NOT infer a determination
            self.assertFalse(by["A2"]["determination"]["available"])
            self.assertEqual(r["allegations_without_evidence"], ["A3"])
    def test_matrix_conflicting_determinations(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "m.csv",
                "allegation_id,allegation,evidence_ref,stance,determination\n"
                "A1,Claim,EV1,supports,substantiated\n"
                "A1,Claim,EV2,contradicts,unsubstantiated\n"))
            a = allegation_matrix(ds)["allegations"][0]
            self.assertFalse(a["determination"]["available"])
            self.assertIn("conflicting", a["determination"]["reason"])
    def test_findings_draft_disclaimer(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "m.csv",
                "allegation_id,allegation,evidence_ref,stance,determination\n"
                "A1,Claim,EV1,supports,\n"))
            r = findings_draft(ds)
            self.assertIn("DRAFT", r["document_status"])
            self.assertIn("no legal conclusions", r["disclaimer"])
            self.assertIsNone(r["sections"][0]["determination_as_supplied"])
            self.assertEqual(r["open_items"]
                             ["allegations_without_supplied_determination"], ["A1"])
    def test_timeline_sort_gap_undated(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "e.csv",
                "date,case_id,event,source_ref\n"
                "2026-03-01,C1,Later,src\n2026-01-01,C1,First,src\n,C1,Undated,src\n"))
            r = case_timeline(ds)
            self.assertEqual([e["event"] for e in r["events"]], ["First", "Later"])
            self.assertEqual(len(r["gaps_over_threshold"]), 1)
            self.assertEqual(len(r["undated_events_date_unavailable"]), 1)
    def test_cli_demo_synthetic_and_masked(self):
        buf = io.StringIO()
        with redirect_stdout(buf): self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertNotIn("Jane Example", buf.getvalue())
        self.assertEqual(out["cases"]["open_cases"], 2)
    def test_cli_missing_file_exit2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["cases", "/nonexistent.csv"]), 2)
    def test_no_legal_conclusions_claimed(self):
        readme = (ROOT / "README.md").read_text().lower()
        self.assertIn("no legal conclusions", readme)
        self.assertIn("own matters only", readme)
    def test_langchain_tools(self):
        from workplaceinv.langchain_tools import TOOLS, case_register as tool_fn
        self.assertEqual(len(TOOLS), 5)
        path = str(ROOT / "examples" / "synthetic_cases.csv")
        fn = getattr(tool_fn, "invoke", None)
        raw = fn({"path": path}) if fn else tool_fn(path)
        self.assertEqual(len(json.loads(raw)["cases"]), 3)
    def test_examples_labeled_synthetic(self):
        self.assertIn("SYNTHETIC", (ROOT / "examples" / "README.md").read_text())
        for csv_file in (ROOT / "examples").glob("*.csv"):
            self.assertIn("SYNTHETIC", csv_file.read_text().splitlines()[0])

if __name__ == "__main__":
    unittest.main()
