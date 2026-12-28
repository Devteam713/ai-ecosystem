
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cloud_security.cli import main
from cloud_security.core import analyze, category_of, combo_flags
ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 27)
def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()
class TestCore(unittest.TestCase):
    def setUp(self):
        self.r = analyze(json.loads((ROOT/"examples/synthetic.json").read_text()), as_of=AS_OF, synthetic=True)
    def test_synthetic_labeled(self):
        self.assertIn("SYNTHETIC", self.r["data_label"])
    def test_storage_score_critical_plus_combo(self):
        # 100 - 40 (critical) - 10 (combination) = 50
        self.assertEqual(self.r["posture_by_category"]["storage"]["score"], 50)
    def test_iam_score_two_highs_plus_combos(self):
        # 100 - 25 - 25 - 10 - 10 = 30
        self.assertEqual(self.r["posture_by_category"]["iam"]["score"], 30)
    def test_absent_category_unavailable_not_100(self):
        self.assertEqual(self.r["posture_by_category"]["encryption"]["score"], "unavailable")
        self.assertEqual(self.r["posture_by_category"]["compute"]["score"], "unavailable")
    def test_passing_logging_scores_100(self):
        self.assertEqual(self.r["posture_by_category"]["logging"]["score"], 100)
    def test_combination_flags(self):
        f = next(x for x in self.r["findings"] if x["id"]=="CLD-001")
        self.assertIn("public_and_unencrypted", f["combination_flags"])
        self.assertIn("public_storage", f["combination_flags"])
        f2 = next(x for x in self.r["findings"] if x["id"]=="CLD-002")
        self.assertIn("privileged_without_mfa", f2["combination_flags"])
    def test_category_keyword_inference_labeled(self):
        f = next(x for x in self.r["findings"] if x["id"]=="CLD-003")
        self.assertEqual(f["category"], "iam")
        self.assertEqual(f["category_basis"], "inferred_from_keywords")
    def test_unclassified_is_other_unavailable_basis(self):
        cat, basis = category_of({"title": "misc note"})
        self.assertEqual(cat, "other"); self.assertEqual(basis, "unavailable")
    def test_queue_critical_first_closed_excluded(self):
        ids = [q["id"] for q in self.r["remediation_queue"]]
        self.assertEqual(ids[0], "CLD-001"); self.assertNotIn("CLD-005", ids)
    def test_missing_flags_not_assumed(self):
        self.assertEqual(combo_flags({}, "storage"), [])
    def test_secret_row_refused_not_echoed(self):
        secret = "sk-" + "A"*32
        r = analyze({"findings":[{"id":"A","title":secret},{"id":"B","title":"ok","severity":"low","status":"open"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["rows_refused_secret_shaped"], ["api_key_prefix"])
        self.assertNotIn(secret, json.dumps(r))
    def test_empty_overall_unavailable(self):
        r = analyze({"findings":[]}, as_of=AS_OF)
        self.assertEqual(r["summary"]["overall_posture_score"], "unavailable")
class TestCli(unittest.TestCase):
    def test_demo(self):
        code, out, _ = run(["demo"]); self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["demo"])
    def test_analyze_file(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"f.json"; p.write_text(json.dumps({"findings":[{"id":"A","title":"x","category":"iam","severity":"high","status":"open"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["posture_by_category"]["iam"]["score"], 75)
    def test_missing_file_exit2(self):
        code, _, err = run(["analyze", "nope-missing.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
    def test_secret_argv_refused_not_echoed(self):
        secret = "sk-" + "B"*32
        code, out, err = run(["analyze", secret])
        self.assertEqual(code, 2); self.assertNotIn(secret, out + err)
if __name__ == "__main__":
    unittest.main()
