
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from project_program_manager.cli import main
from project_program_manager.core import analyze
ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 27)
FAKE = "sk-" + "a" * 24
def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()
class TestGeneric(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def test_synthetic_labeled(self):
        self.assertIn("SYNTHETIC", self.r["data_label"])
    def test_demo_cli(self):
        code, out, _ = run(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["demo"])
    def test_approval_gate_flags(self):
        self.assertTrue(self.r["approval_required"])
        self.assertFalse(self.r["executed"])
    def test_empty_input_unavailable(self):
        r = analyze({}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["rows_supplied"], 0)
        self.assertEqual(r["priority_queue"], [])
    def test_secret_row_refused_not_echoed(self):
        r = analyze({"projects": [{"id": "A", "title": FAKE},
                                     {"id": "B", "title": "ok"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["rows_refused_secret_shaped"],
                         ["api_key_prefix"])
        self.assertNotIn(FAKE, json.dumps(r))
    def test_secret_argv_refused_not_echoed(self):
        code, out, err = run(["analyze", FAKE])
        self.assertEqual(code, 2)
        self.assertNotIn(FAKE, out + err)
    def test_missing_file_exit2(self):
        code, _, err = run(["analyze", "nope-missing.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
    def test_bad_date_exit2(self):
        code, _, err = run(["analyze", str(ROOT / "examples/synthetic.json"),
                            "--as-of", "junk"])
        self.assertEqual(code, 2)
    def test_analyze_file_cli(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "in.json"
            p.write_text(json.dumps({"projects": [{"id": "A"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["coverage"]["rows_accepted"], 1)
    def test_dedupe_by_id(self):
        r = analyze({"projects": [{"id": "A"}, {"id": "a"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)

class TestProjectManager(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def item(self, i):
        return next(x for x in self.r["projects"] if x["id"] == i)
    def test_green_project(self):
        self.assertEqual(self.item("PRJ-001")["rag_computed"], "green")
        self.assertEqual(self.item("PRJ-001")["milestone_completion_pct"], 80.0)
    def test_red_overdue(self):
        i = self.item("PRJ-002")
        self.assertEqual(i["rag_computed"], "red")
        self.assertEqual(i["milestone_overdue_days"], 26)
    def test_amber_due_soon_and_risks(self):
        self.assertEqual(self.item("PRJ-003")["rag_computed"], "amber")
    def test_red_blocked_dependencies(self):
        self.assertEqual(self.item("PRJ-004")["rag_computed"], "red")
    def test_missing_fields_cap_amber(self):
        i = self.item("PRJ-005")
        self.assertEqual(i["rag_computed"], "amber")
        self.assertEqual(i["milestone_completion_pct"], "unavailable")
        self.assertEqual(i["raid"]["issues_open"], "unavailable")
    def test_completed_not_queued(self):
        self.assertNotIn("PRJ-006", [q["id"] for q in self.r["priority_queue"]])

if __name__ == "__main__":
    unittest.main()
