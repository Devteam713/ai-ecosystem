
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from logistics_fulfillment.cli import main
from logistics_fulfillment.core import analyze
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
        r = analyze({"shipments": [{"id": "A", "title": FAKE},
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
            p.write_text(json.dumps({"shipments": [{"id": "A"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["coverage"]["rows_accepted"], 1)
    def test_dedupe_by_id(self):
        r = analyze({"shipments": [{"id": "A"}, {"id": "a"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)

class TestLogistics(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def item(self, i):
        return next(x for x in self.r["shipments"] if x["id"] == i)
    def test_on_time_and_late(self):
        self.assertTrue(self.item("SHP-001")["on_time"])
        self.assertFalse(self.item("SHP-002")["on_time"])
        self.assertIn("delivered_late", self.item("SHP-002")["flags"])
    def test_in_transit_overdue(self):
        i = self.item("SHP-003")
        self.assertIn("in_transit_overdue", i["flags"])
        self.assertEqual(i["in_transit_overdue_days"], 6)
        self.assertEqual(self.r["priority_queue"][0]["id"], "SHP-002")
    def test_missing_promise_on_time_unavailable(self):
        self.assertEqual(self.item("SHP-005")["on_time"], "unavailable")
    def test_cost_per_unit_outlier(self):
        self.assertEqual(self.item("SHP-006")["cost_per_unit"], 60.0)
        self.assertIn("cost_per_unit_outlier", self.item("SHP-006")["flags"])
    def test_carrier_rollup(self):
        a = self.r["summary"]["by_carrier"]["carrier-a"]
        self.assertEqual(a["shipments"], 3)
        self.assertEqual(a["on_time_pct"], 50.0)
    def test_overall_on_time(self):
        # rated: SHP-001 T, 002 F, 006 T -> 66.67
        self.assertEqual(
            self.r["summary"]["on_time_pct_delivered_with_promise"], 66.67)

if __name__ == "__main__":
    unittest.main()
