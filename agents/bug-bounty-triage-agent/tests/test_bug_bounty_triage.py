
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bug_bounty_triage.cli import main
from bug_bounty_triage.core import analyze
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
        r = analyze({"reports": [{"id": "A", "title": FAKE},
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
            p.write_text(json.dumps({"reports": [{"id": "A"}]}))
            code, out, _ = run(["analyze", str(p), "--as-of", "2026-12-27"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["coverage"]["rows_accepted"], 1)
    def test_dedupe_by_id(self):
        r = analyze({"reports": [{"id": "A"}, {"id": "a"}]}, as_of=AS_OF)
        self.assertEqual(r["coverage"]["duplicates_skipped"], 1)

class TestBugBounty(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/synthetic.json").read_text())
        self.r = analyze(self.data, as_of=AS_OF, synthetic=True)
    def item(self, i):
        return next(x for x in self.r["reports"] if x["id"] == i)
    def test_cvss_severity_and_reward_midpoint(self):
        self.assertEqual(self.item("BB-001")["severity"], "critical")
        self.assertEqual(self.item("BB-001")["reward_recommendation"], 2000.0)
    def test_duplicate_no_reward(self):
        self.assertIn("duplicate_candidate", self.item("BB-002")["flags"])
        self.assertEqual(self.item("BB-002")["reward_recommendation"], "unavailable")
    def test_out_of_scope_no_reward(self):
        self.assertIn("asset_out_of_scope", self.item("BB-003")["flags"])
        self.assertEqual(self.item("BB-003")["reward_recommendation"], "unavailable")
    def test_missing_severity_blocks_reward(self):
        self.assertEqual(self.item("BB-004")["severity"], "unavailable")
        self.assertEqual(self.item("BB-004")["reward_recommendation"], "unavailable")
    def test_aged_report_flagged(self):
        self.assertIn("triage_sla_over_14d", self.item("BB-005")["flags"])
        self.assertEqual(self.item("BB-005")["age_days"], 56)
    def test_no_policy_no_invented_reward(self):
        r = analyze({"reports": [{"id": "X", "title": "t", "asset": "a",
                                  "asset_in_scope": True, "severity": "high"}]},
                    as_of=AS_OF)
        self.assertEqual(r["reports"][0]["reward_recommendation"], "unavailable")

if __name__ == "__main__":
    unittest.main()
