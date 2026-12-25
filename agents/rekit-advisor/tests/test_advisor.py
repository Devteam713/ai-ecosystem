import sys, tempfile, unittest
from datetime import date
from pathlib import Path
import importlib.util
_agent_dir = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_agent_dir.parent / "firefly-agent"))
_spec = importlib.util.spec_from_file_location(
    "advisor", _agent_dir / "__init__.py",
    submodule_search_locations=[str(_agent_dir)])
_mod = importlib.util.module_from_spec(_spec)
sys.modules["advisor"] = _mod
_spec.loader.exec_module(_mod)
from advisor.store import Store, default_profile
from advisor.planners import goal_progress, debt_plan, retirement_projection, contribution_room
from advisor.core import manual_assets_summary, unified_net_worth, alerts, unified_brief
from firefly.plaid_data import Snapshot, Coverage

def snap():
    s = Snapshot(accounts=[], transactions=[], inflow_streams=[],
                 outflow_streams=[], liabilities={}, holdings=[],
                 securities=[], coverage=Coverage(),
                 start_date="2026-09-24", end_date="2026-12-22")
    s.accounts = [{"name":"Example Bank","type":"depository","subtype":"checking","mask":"1234",
                   "balances":{"current":1000.0}}]
    s.transactions = [{"amount":600.0,"date":"2026-12-01","merchant_name":"BigStore",
                       "personal_finance_category":{"primary":"GENERAL","detailed":"GENERAL_X"}}]
    s.coverage = Coverage(institutions_ok=["Example Bank"])
    return s

class T(unittest.TestCase):
    def test_goal_math_and_house_default(self):
        gp = goal_progress({"name":"House","target_amount":12000,"saved_amount":2000,
                            "target_date":"2027-12-22"}, 5000, 1000, date(2026,12,22))
        self.assertAlmostEqual(gp["required_monthly"], 10000/12, delta=30)
        self.assertEqual(gp["pct"], 16.7)
        house = default_profile()["goals"][0]
        self.assertIsNone(house["target_amount"])
        self.assertIn("not the savings target", house["note"])
        self.assertEqual(goal_progress(house,0,0)["status"], "needs-target")
    def test_debt_ordering(self):
        debts=[{"name":"Card","balance":5000,"apr":24,"minimum":100},
               {"name":"Loan","balance":1000,"apr":5,"minimum":50}]
        plan = debt_plan(debts, extra_monthly=200)
        self.assertEqual(plan["avalanche_order"], ["Card","Loan"])
        self.assertEqual(plan["snowball_order"], ["Loan","Card"])
        self.assertLessEqual(plan["avalanche"]["total_interest"],
                             plan["snowball"]["total_interest"])
        self.assertIsNotNone(plan["avalanche"]["months"])
    def test_manual_assets_stale_and_net_worth(self):
        profile = default_profile()
        profile["manual_assets"]=[{"name":"Watch","kind":"collectible","value":5000,
            "valued_on":"2026-01-01","source":"appraisal","address":None},
            {"name":"Wallet","kind":"crypto","value":2000,
            "valued_on":"2026-12-20","source":"user","address":"0xabc"}]
        profile["manual_debts"]=[{"name":"IOU","balance":500,"apr":None,"minimum":None,"due_day":None}]
        m = manual_assets_summary(profile["manual_assets"], date(2026,12,22))
        self.assertEqual(m["stale"], ["Watch"]); self.assertEqual(m["total"], 7000)
        unw = unified_net_worth(snap(), profile, date(2026,12,22))
        self.assertEqual(unw["net_worth"], 1000+7000-500)
    def test_alerts_fire(self):
        profile = default_profile()
        profile["manual_assets"]=[{"name":"Watch","kind":"collectible","value":1,
            "valued_on":"2026-01-01","source":"","address":None}]
        profile["manual_debts"]=[{"name":"Card","balance":100,"apr":29,"minimum":25,"due_day":1}]
        from firefly import analysis as ff
        s=snap(); unw=unified_net_worth(s,profile,date(2026,12,22))
        msgs=" ".join(x["message"] for x in alerts(s,profile,ff.analyze(s),unw,date(2026,12,22)))
        for needle in ["Stale valuation","Large outflow","High-APR","no target"]:
            self.assertIn(needle, msgs)
    def test_store_round_trip_and_secret_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            st=Store(Path(d)/"p.json")
            st.add_goal("Trip",3000,"2027-06-01"); st.add_note("Decided: decades view")
            st.add_asset("Truck","vehicle",8000); st.add_vault_doc("Will","legal","~/docs/will.pdf")
            st2=Store(Path(d)/"p.json")
            self.assertEqual(len(st2.data["notes"]),1)
            self.assertEqual(st2.data["vault"][0]["name"],"Will")
            with self.assertRaises(ValueError): st.add_note("my seed phrase is ...")
    def test_brief_renders(self):
        txt=unified_brief(snap(), default_profile(), date(2026,12,22))
        for needle in ["Unified net worth","House down payment","Alerts",
                       "not financial advice","Rekit paper status"]:
            self.assertIn(needle, txt)
    def test_planners_educational(self):
        r=retirement_projection(10000,500,20,6.0)
        self.assertIn("6.0%", str(r["sensitivity"].keys())+str(r["assumptions"]))
        self.assertGreater(r["projected_nominal"], 10000+500*240)
        self.assertEqual(contribution_room(None,0)["status"],"needs-limit-input")
        self.assertEqual(contribution_room(7000,2000)["room_remaining"],5000)

if __name__=="__main__": unittest.main()
