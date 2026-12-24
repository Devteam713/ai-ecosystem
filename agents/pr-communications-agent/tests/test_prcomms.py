import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prcomms.core import *
AO="2026-01-01"
FULL={"id":"r1","headline":"H","body":"B","boilerplate":"BP","media_contact":"p@example.com","quote":"Q","stage":"in_review"}
class T(unittest.TestCase):
    def test_register_do_not_contact(self):
        r=media_register([{"name":"A","beat":"tech","do_not_contact":True},{"name":"B","beat":"tech"}])
        self.assertEqual(r["do_not_contact"],1); self.assertFalse(r["contacts"][0]["contactable"])
        self.assertIn("unavailable",r["contacts"][1]["contact_detail"])
    def test_register_beat_filter(self):
        self.assertEqual(media_register([{"name":"A","beat":"tech"},{"name":"B","beat":"biz"}],beat="tech")["matched"],1)
    def test_release_ready_for_approval(self):
        c=check_release(FULL); self.assertTrue(c["ready_for_approval"]); self.assertFalse(c["approved"]); self.assertFalse(c["sendable_by_this_tool"])
    def test_release_missing_fields(self):
        c=check_release({"id":"r2","headline":"H"}); self.assertIn("body",c["missing_required_fields"]); self.assertFalse(c["ready_for_approval"])
    def test_approval_requires_named_approver(self):
        c=check_release({**FULL,"stage":"approved"}); self.assertFalse(c["approved"]); self.assertTrue(any("approver" in i for i in c["issues"]))
        c2=check_release({**FULL,"stage":"approved","approved_by":"Erik"}); self.assertTrue(c2["approved"])
    def test_send_always_blocked(self):
        s=attempt_send({**FULL,"stage":"approved","approved_by":"Erik"},"x@example.com")
        self.assertFalse(s["sent"]); self.assertTrue(s["blocked"])
    def test_coverage_missing_reach(self):
        c=coverage_summary([{"outlet":"A","sentiment":"positive","reach":100},{"outlet":"A"}])
        self.assertEqual(c["reach_known_total"],100); self.assertEqual(c["reach_missing_items"],1); self.assertEqual(c["by_sentiment_supplied"]["unrated"],1)
    def test_talking_points_flags(self):
        t=talking_points([{"topic":"p","point":"x"},{"topic":"p","point":"y","proof":"s","review_by":"2025-01-01"}],as_of=AO)
        self.assertEqual(t["missing_proof"],1); self.assertEqual(t["stale"],1)
    def test_crisis_gates_and_no_invented_facts(self):
        c=crisis_checklist({},AO); self.assertIn("unavailable",c["confirmed_facts"])
        self.assertTrue(any(s["approval_required"] for s in c["checklist"]))
    def test_secret_refused(self):
        import tempfile,json,os
        with tempfile.NamedTemporaryFile("w",suffix=".json",delete=False) as f:
            json.dump({"contacts":[{"name":"A","password":"x"}]},f); p=f.name
        with self.assertRaises(ValueError): load_book(p)
        os.unlink(p)
if __name__=="__main__": unittest.main()
