
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fpna_budgeting.cli import main
from fpna_budgeting.core import analyze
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
        r = analyze({"budget_lines": [{"id": "A", "title": FAKE},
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
            p.write_text(json.dumps({"budget_lines": [{"id": "A"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["coverage"]["rows_accepted"], 1)
    def test_dedupe_by_id(self):
        r = analyze({"budget_lines": [{"id": "A"}, {"id": "a"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)

class TestFpna(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def item(self, i):
        return next(x for x in self.r["budget_lines"] if x["id"] == i)
    def test_revenue_beat_favorable(self):
        i = self.item("FP-001")
        self.assertEqual(i["variance"], 1500.0)
        self.assertEqual(i["direction"], "favorable")
    def test_expense_overrun_material_unfavorable(self):
        i = self.item("FP-002")
        self.assertEqual(i["variance_pct"], 30.0)
        self.assertEqual(i["direction"], "unfavorable")
        self.assertIn("material_variance", i["flags"])
        self.assertEqual(self.r["priority_queue"][0]["id"], "FP-002")
    def test_expense_saving_favorable(self):
        self.assertEqual(self.item("FP-003")["direction"], "favorable")
    def test_missing_actual_unavailable(self):
        self.assertEqual(self.item("FP-005")["variance"], "unavailable")
        self.assertIn("actual_unavailable", self.item("FP-005")["flags"])
    def test_zero_budget_pct_unavailable(self):
        self.assertEqual(self.item("FP-006")["variance_pct"], "unavailable")
        self.assertIn("spend_or_revenue_on_zero_budget",
                      self.item("FP-006")["flags"])
    def test_forecast_variance(self):
        self.assertEqual(self.item("FP-004")["forecast_variance"], -500.0)

if __name__ == "__main__":
    unittest.main()
