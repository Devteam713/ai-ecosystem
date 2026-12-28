
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from security_engineer.cli import main
from security_engineer.common import secret_shape
from security_engineer.core import analyze
ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 27)
def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()
class TestCore(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/"examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def test_synthetic_labeled(self):
        self.assertIn("SYNTHETIC", self.r["data_label"])
    def test_validation_states(self):
        s = self.r["summary"]["validation_states"]
        self.assertEqual(s["validated_current"], 1)
        self.assertEqual(s["overdue"], 1)
        self.assertEqual(s["failed_validation"], 1)
        self.assertEqual(s["no_validation_date_supplied"], 1)
        self.assertEqual(s["retired"], 1)
        self.assertEqual(s["due_soon"], 1)
    def test_missing_is_unavailable_not_invented(self):
        c = next(x for x in self.r["controls"] if x["id"]=="CTL-004")
        self.assertEqual(c["effectiveness"], "unavailable")
        self.assertEqual(c["validation_due"], "unavailable")
        self.assertNotIn("owner", c["design_gaps"])  # owner supplied
        self.assertIn("evidence", c["design_gaps"])
    def test_word_effectiveness_mapped_labeled(self):
        c = next(x for x in self.r["controls"] if x["id"]=="CTL-002")
        self.assertEqual(c["effectiveness"], 60.0)
        self.assertEqual(c["effectiveness_basis"], "word_mapped")
    def test_fraction_effectiveness_scaled(self):
        c = next(x for x in self.r["controls"] if x["id"]=="CTL-006")
        self.assertEqual(c["effectiveness"], 80.0)
    def test_priority_failed_first(self):
        self.assertEqual(self.r["priority_queue"][0]["id"], "CTL-003")
    def test_design_score_full_control(self):
        c = next(x for x in self.r["controls"] if x["id"]=="CTL-001")
        self.assertEqual(c["design_completeness_score"], 100)
        self.assertEqual(c["design_gaps"], [])
    def test_dedupe_by_id(self):
        r = analyze({"controls":[{"id":"A","title":"x"},{"id":"a","title":"y"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)
        self.assertEqual(r["summary"]["controls"], 1)
    def test_empty_unavailable_pct(self):
        r = analyze({"controls":[]}, as_of=AS_OF)
        self.assertEqual(r["summary"]["validated_current_pct"], "unavailable")
    def test_secret_row_refused_not_echoed(self):
        secret = "sk-" + "A"*32
        r = analyze({"controls":[{"id":"A","title":secret},{"id":"B","title":"ok"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["rows_refused_secret_shaped"], ["api_key_prefix"])
        self.assertNotIn(secret, json.dumps(r))
class TestCli(unittest.TestCase):
    def test_demo(self):
        code, out, _ = run(["demo"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["demo"])
    def test_analyze_file(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"c.json"; p.write_text(json.dumps({"controls":[{"id":"A","title":"x"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["summary"]["controls"], 1)
    def test_missing_file_exit2(self):
        code, _, err = run(["analyze", "nope-missing.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
    def test_secret_argv_refused_not_echoed(self):
        secret = "sk-" + "B"*32
        code, out, err = run(["analyze", secret])
        self.assertEqual(code, 2)
        self.assertNotIn(secret, out + err)
    def test_bad_date_exit2(self):
        code, _, err = run(["analyze", str(ROOT/"examples/synthetic.json"), "--as-of", "junk"])
        self.assertEqual(code, 2)
if __name__ == "__main__":
    unittest.main()
