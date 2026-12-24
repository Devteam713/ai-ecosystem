import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from statuscomms.cli import main
from statuscomms.drafts import status_draft, STATUSES
from statuscomms.impact import impact_summary
from statuscomms.cadence import cadence_tracker
from statuscomms.ingest import IngestError

ROOT = Path(__file__).resolve().parent.parent
SYN = json.loads((ROOT / "examples/synthetic_status.json").read_text())

class TestDrafts(unittest.TestCase):
    def test_all_four_statuses_draft_unposted(self):
        for st in STATUSES:
            r = status_draft({**SYN, "status": st})
            self.assertEqual(r["status"], st)
            self.assertFalse(r["posted"])
            self.assertTrue(r["draft"])
            self.assertIn("checkout-api (synthetic)", r["body"])
    def test_no_approver_never_ready(self):
        r = status_draft({**SYN, "approved": True})  # approved but unnamed
        self.assertFalse(r["ready_to_post"])
        self.assertFalse(r["posted"])
    def test_named_approver_plus_approval_ready_but_unposted(self):
        r = status_draft({**SYN, "approved": True}, approver="Erik (test)")
        self.assertTrue(r["ready_to_post"])
        self.assertFalse(r["posted"])  # tool never posts
        self.assertEqual(r["approval"]["approver"], "Erik (test)")
    def test_named_approver_without_approval_not_ready(self):
        r = status_draft(SYN, approver="Erik (test)")
        self.assertFalse(r["ready_to_post"])
    def test_invalid_status_rejected_not_guessed(self):
        with self.assertRaises(IngestError):
            status_draft({"status": "banana"})
        with self.assertRaises(IngestError):
            status_draft({})
    def test_missing_fields_unavailable(self):
        r = status_draft({"status": "investigating"})
        self.assertEqual(r["services"], "unavailable")
        self.assertEqual(r["customer_impact"], "unavailable")
        self.assertTrue(any("next_update_at unavailable" in w for w in r["warnings"]))

class TestImpact(unittest.TestCase):
    def test_summary_from_supplied(self):
        r = impact_summary(SYN)
        self.assertEqual(r["worst_supplied_state"], "partial_outage")
        self.assertEqual(r["counts_by_state"]["degraded"], 1)
        self.assertEqual(r["duration_minutes"], 90.0)
        self.assertEqual(r["regions"], ["synthetic-region-1"])
    def test_missing_count_unavailable_not_estimated(self):
        self.assertEqual(impact_summary(SYN)["affected_customers"], "unavailable")
        r = impact_summary({**SYN, "affected_customers": "lots"})
        self.assertEqual(r["affected_customers"], "unavailable")
        r = impact_summary({**SYN, "affected_customers": 1234})
        self.assertEqual(r["affected_customers"], 1234)
    def test_unknown_state_flagged(self):
        r = impact_summary({"services": [{"name": "x", "status": "wobbly"}]})
        self.assertEqual(r["services"][0]["state"], "unavailable")
        self.assertEqual(r["worst_supplied_state"], "unavailable")

class TestCadence(unittest.TestCase):
    def test_gap_exceeding_cadence(self):
        r = cadence_tracker(SYN)
        self.assertEqual(r["gaps_exceeding_cadence"], 1)
        self.assertEqual(r["gaps"][0]["gap_minutes"], 45.0)
        self.assertFalse(r["next_update_overdue"])
        self.assertEqual(r["next_update_due"], "2026-12-20T15:50:00+00:00")
    def test_overdue_next_update(self):
        r = cadence_tracker(SYN, as_of="2026-12-20T16:20:00Z")
        self.assertTrue(r["next_update_overdue"])
        self.assertEqual(r["overdue_by_minutes"], 30.0)
    def test_resolved_closes_cadence(self):
        data = {**SYN, "updates": SYN["updates"] + [
            {"posted_at": "2026-12-20T15:30:00Z", "status": "resolved",
             "message": "done"}]}
        r = cadence_tracker(data, as_of="2026-12-25T00:00:00Z")
        self.assertTrue(r["resolved"])
        self.assertFalse(r["next_update_overdue"])
        self.assertIn("none (resolved)", r["next_update_due"])
    def test_no_cadence_unavailable(self):
        data = {k: v for k, v in SYN.items() if k != "cadence_minutes"}
        r = cadence_tracker(data)
        self.assertEqual(r["cadence_minutes"], "unavailable")
        self.assertEqual(r["next_update_overdue"], "unavailable")

class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()
    def test_demo(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertTrue(all(not v["posted"] and not v["ready_to_post"]
                            for v in d["drafts_by_status"].values()))
    def test_missing_file_exit_2(self):
        code, _, err = self.run_cli(["impact", "/nonexistent.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
    def test_draft_status_flag(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.json"; p.write_text(json.dumps(SYN))
            code, out, _ = self.run_cli(["draft", str(p), "--status", "resolved"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["status"], "resolved")

if __name__ == "__main__":
    unittest.main()
