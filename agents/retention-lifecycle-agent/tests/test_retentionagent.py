
import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from retentionagent.cli import main
from retentionagent.ingest import load_rows
from retentionagent.core import cohort_retention, churn_risk, lifecycle
from retentionagent.winback import winback_drafts

DATA = """# SYNTHETIC SAMPLE
customer_id,date,amount
A,2026-01-05,10
A,2026-02-05,10
A,2026-06-05,10
B,2026-01-10,20
C,2026-06-01,30
D,2026-03-01,40
D,2026-04-01,40
,bad-date,99
"""

def write(tmp, name, text):
    p = Path(tmp) / name; p.write_text(text); return str(p)

class TestRetention(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_rows(write(self.tmp.name, "a.csv", DATA))
    def tearDown(self): self.tmp.cleanup()

    def test_cohort_table(self):
        r = cohort_retention(self.ds)
        self.assertTrue(r["available"]); self.assertEqual(r["skipped_rows"], 1)
        jan = [c for c in r["cohorts"] if c["cohort"] == "2026-01"][0]
        self.assertEqual(jan["customers"], 2)
        self.assertEqual(jan["periods"][0]["retention_pct"], 100.0)
        self.assertEqual(jan["periods"][1]["retention_pct"], 50.0)  # only A in Feb
    def test_lifecycle_segments_as_of(self):
        r = lifecycle(self.ds, as_of="2026-06-15")
        counts = {s: v["count"] for s, v in r["segments"].items()}
        # A active (recency 10, 3 acts), B dormant (156d), C new (14d old),
        # D at_risk (75d)
        self.assertEqual(counts, {"new": 1, "active": 1, "loyal": 0,
                                  "at_risk": 1, "dormant": 1})
        self.assertEqual(r["as_of_basis"], "supplied --as-of")
    def test_default_as_of_is_max_date(self):
        r = lifecycle(self.ds)
        self.assertEqual(r["as_of"], "2026-06-05")
        self.assertIn("max activity date", r["as_of_basis"])
    def test_churn_risk_flags(self):
        r = churn_risk(self.ds, as_of="2026-06-15")
        by = {c["customer_id"]: c for c in r["flagged"]}
        self.assertEqual(set(by), {"B", "D"})
        self.assertEqual(by["B"]["risk_level"], "high")
        self.assertTrue(any("only 1 recorded" in x for x in by["B"]["reasons"]))
        self.assertIn("no churn probability", r["method"])
    def test_winback_draft_pending_approval(self):
        r = winback_drafts(self.ds, segment="dormant", as_of="2026-06-15")
        self.assertEqual(r["status"], "draft_pending_approval")
        self.assertFalse(r["sent"]); self.assertEqual(r["audience_count"], 1)
        self.assertIn("{{first_name}}", r["draft"]["body"])
    def test_winback_approved_still_not_sent(self):
        r = winback_drafts(self.ds, segment="dormant", as_of="2026-06-15",
                           approved_by="Erik")
        self.assertEqual(r["status"], "approved_for_manual_send")
        self.assertFalse(r["sent"])
        self.assertIn("nothing was sent", r["note"])
    def test_winback_bad_segment(self):
        with self.assertRaises(ValueError):
            winback_drafts(self.ds, segment="loyal")
    def test_no_usable_rows_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "x.csv", "customer_id,date\n,bad\n"))
            self.assertFalse(cohort_retention(ds)["available"])
            self.assertFalse(lifecycle(ds)["available"])
    def test_revenue_missing_is_none_not_zero(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "x.csv",
                                 "customer_id,date\nA,2026-06-01\n"))
            r = lifecycle(ds, as_of="2026-06-15")
            cust = r["segments"]["new"]["customers"][0]
            self.assertIsNone(cust["revenue"])
    def test_cli_demo_and_errors(self):
        buf = io.StringIO()
        with redirect_stdout(buf): self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertFalse(out["winback_draft"]["sent"])
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["cohorts", "/nonexistent.csv"]), 2)
    def test_langchain_tools(self):
        from retentionagent.langchain_tools import TOOLS, winback_draft
        self.assertEqual(len(TOOLS), 4)
        path = str(Path(__file__).resolve().parent.parent /
                   "examples" / "synthetic_activity.csv")
        fn = getattr(winback_draft, "invoke", None)
        raw = fn({"path": path}) if fn else winback_draft(path)
        self.assertEqual(json.loads(raw)["status"], "draft_pending_approval")

if __name__ == "__main__":
    unittest.main()
