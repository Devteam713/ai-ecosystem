
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from advertising_paid_media.cli import main
from advertising_paid_media.core import analyze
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
        r = analyze({"campaigns": [{"id": "A", "title": FAKE},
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
            p.write_text(json.dumps({"campaigns": [{"id": "A"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["coverage"]["rows_accepted"], 1)
    def test_dedupe_by_id(self):
        r = analyze({"campaigns": [{"id": "A"}, {"id": "a"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)

class TestPaidMedia(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def item(self, i):
        return next(x for x in self.r["campaigns"] if x["id"] == i)
    def test_efficient_campaign_metrics(self):
        i = self.item("AD-001")
        self.assertEqual(i["ctr_pct"], 4.0)
        self.assertEqual(i["cpc"], 1.25)
        self.assertEqual(i["cpa"], 12.5)
        self.assertEqual(i["roas"], 4.0)
    def test_zero_conversion_waste_top(self):
        self.assertIn("spend_with_zero_conversions", self.item("AD-002")["flags"])
        self.assertEqual(self.r["priority_queue"][0]["id"], "AD-002")
    def test_low_ctr_and_roas_flags(self):
        f = self.item("AD-003")["flags"]
        self.assertIn("ctr_below_0_5pct", f)
        self.assertIn("roas_below_1", f)
    def test_missing_revenue_roas_unavailable(self):
        self.assertEqual(self.item("AD-004")["roas"], "unavailable")
    def test_missing_clicks_ctr_unavailable(self):
        self.assertEqual(self.item("AD-005")["ctr_pct"], "unavailable")
    def test_paused_not_queued(self):
        self.assertNotIn("AD-006", [q["id"] for q in self.r["priority_queue"]])

if __name__ == "__main__":
    unittest.main()
