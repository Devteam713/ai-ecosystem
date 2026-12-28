
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from purple_team.cli import main
from purple_team.core import analyze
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
        r = analyze({"exercises": [{"id": "A", "title": FAKE},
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
            p.write_text(json.dumps({"exercises": [{"id": "A"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["coverage"]["rows_accepted"], 1)
    def test_dedupe_by_id(self):
        r = analyze({"exercises": [{"id": "A"}, {"id": "a"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)

class TestPurpleTeam(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def item(self, i):
        return next(x for x in self.r["exercises"] if x["id"] == i)
    def test_detection_rate(self):
        self.assertEqual(self.item("PT-001")["detection_rate_pct"], 85.0)
        self.assertEqual(self.item("PT-002")["detection_rate_pct"], 45.0)
    def test_missing_auth_flagged_and_excluded(self):
        self.assertIn("authorization_ref_missing", self.item("PT-003")["flags"])
        # PT-003's 100% must not lift the authorized-only mean:
        # (85+45+100)/3 = 76.67
        self.assertEqual(
            self.r["summary"]["mean_detection_rate_pct_authorized_only"], 76.67)
    def test_missing_counts_unavailable(self):
        self.assertEqual(self.item("PT-005")["detection_rate_pct"], "unavailable")
        self.assertEqual(self.item("PT-005")["exercise_score"], "unavailable")
    def test_open_lessons(self):
        self.assertEqual(self.item("PT-002")["lessons_open"], 5)
        self.assertEqual(self.r["summary"]["open_lessons_total"], 8)
    def test_weak_exercise_top_priority(self):
        # PT-003 missing auth (200) outranks PT-002 weak detection
        self.assertEqual(self.r["priority_queue"][0]["id"], "PT-003")
    def test_planned_not_queued(self):
        self.assertNotIn("PT-006", [q["id"] for q in self.r["priority_queue"]])

if __name__ == "__main__":
    unittest.main()
