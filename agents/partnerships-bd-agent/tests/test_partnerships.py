import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from partnerships.core import *
AO="2026-01-01"
class T(unittest.TestCase):
    def test_register_filter(self):
        r=partner_register([{"name":"A","type":"reseller"},{"name":"B","type":"tech"}],type="reseller")
        self.assertEqual(r["matched"],1); self.assertEqual(r["by_type"]["tech"],1)
    def test_pipeline_weighted_and_missing(self):
        p=pipeline([{"stage":"proposal","value":10000},{"stage":"qualified"}])
        self.assertEqual(p["weighted_pipeline"],5000.0); self.assertEqual(p["deals_missing_value"],1)
    def test_pipeline_supplied_probability(self):
        self.assertEqual(pipeline([{"stage":"negotiation","value":8000,"probability":0.6}])["weighted_pipeline"],4800.0)
    def test_commission_math(self):
        r=referrals_summary([{"partner":"A","status":"closed_won","deal_value":20000,"commission_rate_pct":10,"commission_paid":500},{"partner":"A","status":"open"}])
        a=r["by_partner"]["A"]; self.assertEqual(a["commission_due"],2000.0); self.assertEqual(a["commission_outstanding"],1500.0); self.assertEqual(a["conversion_pct"],50.0)
    def test_commission_unavailable_when_rate_missing(self):
        r=referrals_summary([{"partner":"A","status":"closed_won"}])
        self.assertEqual(r["closed_missing_value_or_rate"],1); self.assertEqual(r["commission_due_total"],0.0)
    def test_comarketing_overdue_and_gate(self):
        c=comarketing_tasks([{"task":"x","status":"open","due_date":"2025-12-01","external":True},{"task":"y","status":"done","due_date":"2025-01-01"}],AO)
        self.assertEqual(len(c["overdue"]),1); self.assertTrue(c["overdue"][0]["approval_required"])
    def test_agreement_alerts_missing_named(self):
        a=agreement_alerts([{"name":"A","agreement_end":"2026-02-01"},{"name":"B"}],90,AO)
        self.assertEqual(len(a["alerts"]),1); self.assertEqual(a["missing_agreement_end"],["B"])
    def test_scorecard_insufficient(self):
        s=partner_scorecard({"name":"Z"},[],[],[]); self.assertIsNone(s["score"]); self.assertEqual(s["band"],"insufficient_data")
    def test_scorecard_math(self):
        s=partner_scorecard({"name":"A"},[{"partner":"A","stage":"closed_won"}],[{"partner":"A","status":"closed_won"}],[{"partner":"A","status":"done"}])
        self.assertEqual(s["score"],100.0)
    def test_secret_refused(self):
        import tempfile,json,os
        with tempfile.NamedTemporaryFile("w",suffix=".json",delete=False) as f:
            json.dump({"partners":[{"name":"A","token":"x"}]},f); p=f.name
        with self.assertRaises(ValueError): load_book(p)
        os.unlink(p)
if __name__=="__main__": unittest.main()
