import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from procurement.cli import main
from procurement.quotes import compare_quotes
from procurement.requests import add_request, transition
from procurement.store import ProcurementError
from procurement.vendors import add_contract, add_vendor, renewal_alerts, spend_by_category
def empty(): return {"vendors":[],"contracts":[],"requests":[]}
class TestVendorsContracts(unittest.TestCase):
    def test_add_vendor_duplicate(self):
        s=empty(); add_vendor(s,{"name":"Acme","category":"hosting"})
        with self.assertRaises(ProcurementError): add_vendor(s,{"name":"Acme"})
    def test_renewal_alerts_and_unavailable(self):
        contracts=[{"vendor":"A","annual_spend":100,"renewal_date":"2027-01-15"},
                   {"vendor":"B","annual_spend":100,"renewal_date":"2027-12-01"},
                   {"vendor":"C","annual_spend":100,"renewal_date":None},
                   {"vendor":"D","annual_spend":100,"renewal_date":"2026-12-01"}]
        r=renewal_alerts(contracts,90,"2026-12-24")
        self.assertEqual([a["vendor"] for a in r["alerts"]],["D","A"])
        self.assertTrue(r["alerts"][0]["overdue"]); self.assertEqual(r["alerts"][1]["days_until_renewal"],22)
        self.assertEqual(r["unavailable"][0]["vendor"],"C")
    def test_spend_by_category(self):
        r=spend_by_category([{"category":"hosting","annual_spend":300},{"category":"hosting","annual_spend":100},{"category":"office","annual_spend":100}])
        self.assertEqual(r["total_annual_spend"],500)
        self.assertEqual(r["by_category"][0],{"category":"hosting","annual_spend":400.0,"share_pct":80.0})
    def test_bad_contract_rejected(self):
        s=empty()
        with self.assertRaises(ProcurementError): add_contract(s,{"vendor":"A","annual_spend":-5})
        with self.assertRaises(ValueError): add_contract(s,{"vendor":"A","annual_spend":5,"renewal_date":"not-a-date"})
class TestQuotes(unittest.TestCase):
    def test_weighted_scoring(self):
        r=compare_quotes([{"vendor":"Cheap","price":100,"terms":1,"support":1},{"vendor":"Pricey","price":200,"terms":5,"support":5}])
        scores={q["vendor"]:q["weighted_score"] for q in r["quotes"]}
        self.assertEqual(scores["Cheap"],50.0); self.assertEqual(scores["Pricey"],50.0)
    def test_missing_factor_renormalized_and_stated(self):
        r=compare_quotes([{"vendor":"A","price":100},{"vendor":"B","price":200,"terms":5,"support":5}])
        a=[q for q in r["quotes"] if q["vendor"]=="A"][0]
        self.assertEqual(a["missing_factors"],["terms","support"]); self.assertIn("renormalized",a["note"])
    def test_bad_weights(self):
        with self.assertRaises(ProcurementError): compare_quotes([{"vendor":"A","price":1}],{"price":0.5,"terms":0.5,"support":0.5})
class TestRequests(unittest.TestCase):
    def test_happy_path_human_gate(self):
        s=empty(); add_request(s,{"id":"PR-1","item":"laptops","estimated_cost":9000})
        transition(s,"PR-1","pending"); r=transition(s,"PR-1","approved",approver="Erik")
        self.assertEqual(r["status"],"approved"); self.assertEqual(r["decided_by"],"Erik")
        self.assertIn("no purchase",r["note"])
    def test_illegal_transitions_and_no_approver(self):
        s=empty(); add_request(s,{"id":"PR-1","item":"x"})
        with self.assertRaises(ProcurementError): transition(s,"PR-1","approved",approver="Erik")  # draft cannot skip pending
        transition(s,"PR-1","pending")
        with self.assertRaises(ProcurementError): transition(s,"PR-1","approved")  # no named human
        transition(s,"PR-1","rejected",approver="Erik")
        with self.assertRaises(ProcurementError): transition(s,"PR-1","pending")  # terminal
class TestCliDemoTools(unittest.TestCase):
    def run_cli(self,argv):
        out,err=io.StringIO(),io.StringIO()
        with redirect_stdout(out),redirect_stderr(err): code=main(argv)
        return code,out.getvalue(),err.getvalue()
    def test_cli_flow(self):
        with tempfile.TemporaryDirectory() as t:
            store=str(Path(t)/"s.json")
            self.assertEqual(self.run_cli(["add-vendor","--store",store,"--name","Acme"])[0],0)
            self.assertEqual(self.run_cli(["add-contract","--store",store,"--vendor","Acme","--annual-spend","1200","--category","hosting","--renewal-date","2027-01-10"])[0],0)
            code,out,_=self.run_cli(["spend","--store",store]); self.assertEqual(json.loads(out)["total_annual_spend"],1200)
            code,out,_=self.run_cli(["renewals","--store",store,"--within-days","90","--as-of","2026-12-24"])
            self.assertEqual(len(json.loads(out)["alerts"]),1)
            self.run_cli(["add-request","--store",store,"--id","PR-1","--item","x"])
            self.run_cli(["submit-request","--store",store,"--id","PR-1"])
            code,out,_=self.run_cli(["approve-request","--store",store,"--id","PR-1","--approver","Erik"])
            self.assertEqual(json.loads(out)["status"],"approved")
            code,_,err=self.run_cli(["compare-quotes",str(Path(t)/"missing.json")]); self.assertEqual(code,2)
    def test_demo_synthetic(self):
        code,out,_=self.run_cli(["demo"]); d=json.loads(out)
        self.assertIn("SYNTHETIC",d["data_label"]); self.assertEqual(d["spend"]["total_annual_spend"],18000)
        self.assertEqual(d["quote_comparison"]["winner"],"Delta Host")
    def test_langchain_tools_plain(self):
        from procurement.langchain_tools import TOOLS, SYSTEM_PROMPT
        self.assertEqual(len(TOOLS),3); self.assertIn("NEVER buy",SYSTEM_PROMPT)
if __name__=="__main__": unittest.main()
