
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from security_architect.cli import main
from security_architect.core import analyze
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
        r = analyze({"components": [{"id": "A", "title": FAKE},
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
            p.write_text(json.dumps({"components": [{"id": "A"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["coverage"]["rows_accepted"], 1)
    def test_dedupe_by_id(self):
        r = analyze({"components": [{"id": "A"}, {"id": "a"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)

class TestSecurityArchitect(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def item(self, i):
        return next(x for x in self.r["components"] if x["id"] == i)
    def test_stride_completeness(self):
        self.assertEqual(self.item("ARC-001")["stride_completeness_pct"], 100.0)
        self.assertEqual(self.item("ARC-002")["stride_completeness_pct"], 33.33)
    def test_residual_threats(self):
        self.assertEqual(self.item("ARC-002")["residual_threats"], 6)
        self.assertEqual(self.item("ARC-004")["residual_threats"], "unavailable")
    def test_unrecognized_category_flagged_not_counted(self):
        self.assertIn("stride_category_unrecognized", self.item("ARC-005")["flags"])
        self.assertEqual(self.item("ARC-005")["stride_completeness_pct"], 100.0)
    def test_missing_classification_and_boundary(self):
        f = self.item("ARC-004")["flags"]
        self.assertIn("data_classification_missing", f)
        self.assertIn("trust_boundaries_missing", f)
        self.assertIn("no_review_date_supplied", f)
    def test_review_states(self):
        s = self.r["summary"]["review_states"]
        self.assertEqual(s["overdue"], 1)
        self.assertEqual(s["retired"], 1)
        self.assertEqual(s["due_soon"], 1)
    def test_priority_order(self):
        self.assertEqual(self.r["priority_queue"][0]["id"], "ARC-002")

if __name__ == "__main__":
    unittest.main()
