
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cryptography_engineer.cli import main
from cryptography_engineer.core import analyze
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
        r = analyze({"crypto_assets": [{"id": "A", "title": FAKE},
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
            p.write_text(json.dumps({"crypto_assets": [{"id": "A"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["coverage"]["rows_accepted"], 1)
    def test_dedupe_by_id(self):
        r = analyze({"crypto_assets": [{"id": "A"}, {"id": "a"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)

class TestCryptographyEngineer(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def item(self, i):
        return next(x for x in self.r["crypto_assets"] if x["id"] == i)
    def test_current_strong_not_queued(self):
        self.assertEqual(self.item("CRY-001")["rotation_state"], "current")
        self.assertNotIn("CRY-001", [q["id"] for q in self.r["priority_queue"]])
    def test_weak_md5_flagged(self):
        self.assertIn("weak_algorithm_md5", self.item("CRY-002")["weakness_flags"])
    def test_expired_top_priority(self):
        self.assertEqual(self.item("CRY-003")["rotation_state"], "expired")
        self.assertEqual(self.r["priority_queue"][0]["id"], "CRY-003")
    def test_rotation_due_soon(self):
        self.assertEqual(self.item("CRY-004")["rotation_state"],
                         "rotation_due_soon")
    def test_small_rsa_and_ecb(self):
        self.assertIn("rsa_under_2048_bits", self.item("CRY-005")["weakness_flags"])
        self.assertIn("ecb_mode", self.item("CRY-006")["weakness_flags"])
    def test_missing_owner_date_gaps(self):
        g = self.item("CRY-006")["inventory_gaps"]
        self.assertIn("owner", g); self.assertIn("rotation_due", g)

if __name__ == "__main__":
    unittest.main()
