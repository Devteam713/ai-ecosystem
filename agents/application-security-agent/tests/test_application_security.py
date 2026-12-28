
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from application_security.cli import main
from application_security.core import analyze, map_owasp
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
    def test_supplied_owasp_code(self):
        f = next(x for x in self.r["findings"] if x["id"]=="APP-001")
        self.assertTrue(f["owasp"].startswith("A01:2021"))
        self.assertEqual(f["owasp_basis"], "supplied_code")
    def test_keyword_inference_labeled(self):
        f = next(x for x in self.r["findings"] if x["id"]=="APP-002")
        self.assertTrue(f["owasp"].startswith("A03:2021"))
        self.assertEqual(f["owasp_basis"], "inferred_from_keywords")
    def test_supplied_owasp_name_and_cvss_band(self):
        f = next(x for x in self.r["findings"] if x["id"]=="APP-003")
        self.assertTrue(f["owasp"].startswith("A02:2021"))
        self.assertEqual(f["severity"], "medium")  # 5.5 CVSS band
    def test_critical_sla_breached(self):
        f = next(x for x in self.r["findings"] if x["id"]=="APP-001")
        self.assertEqual(f["sla_days"], 7)
        self.assertEqual(f["sla_state"], "breached")
    def test_missing_severity_sla_unavailable(self):
        f = next(x for x in self.r["findings"] if x["id"]=="APP-005")
        self.assertEqual(f["severity"], "unavailable")
        self.assertEqual(f["sla_state"], "sla_unavailable")
        self.assertEqual(f["priority_score"], "unavailable")
    def test_closed_excluded_from_queue(self):
        ids = [q["id"] for q in self.r["remediation_queue"]]
        self.assertNotIn("APP-004", ids); self.assertNotIn("APP-006", ids)
        self.assertEqual(ids[0], "APP-001")
    def test_unmapped_owasp_unavailable(self):
        code, basis = map_owasp({"title": "Something odd happened"})
        self.assertIsNone(code); self.assertEqual(basis, "unavailable")
    def test_dedupe(self):
        r = analyze({"findings":[{"id":"A","title":"x"},{"id":"a","title":"x"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)
    def test_secret_row_refused_not_echoed(self):
        secret = "sk-" + "A"*32
        r = analyze({"findings":[{"id":"A","title":secret},{"id":"B","title":"ok"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["rows_refused_secret_shaped"], ["api_key_prefix"])
        self.assertNotIn(secret, json.dumps(r))
class TestCli(unittest.TestCase):
    def test_demo(self):
        code, out, _ = run(["demo"]); self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["demo"])
    def test_analyze_file(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"f.json"; p.write_text(json.dumps({"findings":[{"id":"A","title":"x","severity":"high","status":"open","discovered":"2026-12-27"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["summary"]["open"], 1)
    def test_missing_file_exit2(self):
        code, _, err = run(["analyze", "nope-missing.json"])
        self.assertEqual(code, 2); self.assertIn("error:", err)
    def test_secret_argv_refused_not_echoed(self):
        secret = "sk-" + "B"*32
        code, out, err = run(["analyze", secret])
        self.assertEqual(code, 2); self.assertNotIn(secret, out + err)
    def test_bad_date_exit2(self):
        code, _, _ = run(["analyze", str(ROOT/"examples/synthetic.json"), "--as-of", "junk"])
        self.assertEqual(code, 2)
if __name__ == "__main__":
    unittest.main()
