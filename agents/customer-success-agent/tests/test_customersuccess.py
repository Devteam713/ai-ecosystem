import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from customersuccess.core import *
AO="2026-01-01"
HEALTHY={"name":"H","usage_pct":90,"seats":10,"active_users":9,"open_support_tickets":0,"support_csat":5,"last_active_days_ago":1,"renewal_date":"2027-01-01"}
RISKY={"name":"R","usage_pct":10,"seats":10,"active_users":1,"open_support_tickets":6,"support_csat":2,"last_active_days_ago":120,"renewal_date":"2026-01-20"}
class T(unittest.TestCase):
    def test_healthy_band(self): self.assertEqual(health_score(HEALTHY,AO)["band"],"healthy")
    def test_risky_band(self): self.assertEqual(health_score(RISKY,AO)["band"],"at_risk")
    def test_missing_is_unavailable_not_zero(self):
        h=health_score({"name":"X"},AO); self.assertIsNone(h["score"]); self.assertEqual(h["band"],"insufficient_data"); self.assertEqual(len(h["unavailable"]),5)
    def test_partial_coverage_renormalizes(self):
        h=health_score({"name":"P","usage_pct":80},AO); self.assertEqual(h["score"],80.0); self.assertEqual(h["coverage_pct"],30)
    def test_onboarding_overdue(self):
        o=onboarding_status({"name":"A","onboarding_milestones":[{"name":"K","completed_date":"2025-01-01"},{"name":"I","due_date":"2025-12-01"}]},AO)
        self.assertEqual(o["pct_complete"],50.0); self.assertEqual(len(o["overdue"]),1); self.assertEqual(o["status"],"blocked_overdue")
    def test_onboarding_unavailable(self): self.assertEqual(onboarding_status({"name":"A"},AO)["status"],"unavailable")
    def test_renewal_risk_and_missing(self):
        r=renewal_risk([RISKY,{"name":"NoDate"}],90,AO)
        self.assertEqual(r["alerts"][0]["risk"],"critical"); self.assertEqual(r["missing_renewal_date"],["NoDate"])
    def test_qbr_draft_gate_and_unavailable(self):
        q=qbr_brief({"name":"A"},AO); self.assertTrue(q["draft_only"]); self.assertIn("unavailable",str(q["wins"])); self.assertIn("approval",q["approval_gate"])
    def test_playbook_gates_customer_facing(self):
        t=playbook_tasks([RISKY],AO)["tasks"]
        self.assertTrue(any(x["approval_required"] for x in t)); self.assertTrue(any(x["kind"]=="save_play" for x in t))
    def test_summary_arr_missing(self):
        s=portfolio_summary([{"name":"A","arr":100},{"name":"B"}],AO)
        self.assertEqual(s["arr_known_total"],100.0); self.assertEqual(s["arr_missing_accounts"],1)
    def test_secret_refused(self):
        import tempfile,json,os
        with tempfile.NamedTemporaryFile("w",suffix=".json",delete=False) as f:
            json.dump({"accounts":[{"name":"A","api_key":"x"}]},f); p=f.name
        with self.assertRaises(ValueError): load_accounts(p)
        os.unlink(p)
if __name__=="__main__": unittest.main()
