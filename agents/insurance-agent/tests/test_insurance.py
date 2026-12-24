import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from insurance.cli import main
from insurance.register import (annual_premium, claim_summary, coverage_gaps,
                                load_json, register_summary, renewal_alerts)
ROOT = Path(__file__).resolve().parent.parent
DATA = load_json(ROOT/"examples"/"synthetic_policies.json")
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf): code = main(args)
    return code, buf.getvalue()

class TestRegister(unittest.TestCase):
    def test_annualising_and_total(self):
        self.assertEqual(annual_premium({"premium":100,"premium_frequency":"monthly"}), 1200.0)
        self.assertEqual(annual_premium({"premium":300,"premium_frequency":"quarterly"}), 1200.0)
        self.assertIsNone(annual_premium({"premium":None}))
        r = register_summary(DATA["policies"])
        self.assertEqual(r["annual_premium_total"], 3600.0)  # 1200+1200+1200
        self.assertEqual(r["premium_total_covers"], "3 of 4 policies")
        self.assertEqual(r["missing_premium_types"], ["umbrella"])
    def test_bad_frequency(self):
        with self.assertRaises(ValueError):
            annual_premium({"premium":10,"premium_frequency":"weekly"})
    def test_renewals_days_until(self):
        r = renewal_alerts(DATA["policies"], as_of="2026-01-01", within_days=90)
        auto = [a for a in r["alerts"] if a["type"]=="auto"][0]
        self.assertEqual(auto["days_until"], 30)
        self.assertEqual(r["missing_renewal_date_types"], ["umbrella"])
        self.assertEqual([a["type"] for a in r["alerts"]], ["auto","health","home"])
    def test_overdue_flagged(self):
        r = renewal_alerts([{"type":"auto","renewal_date":"2025-12-01"}],
                           as_of="2026-01-01")
        self.assertTrue(r["alerts"][0]["overdue"])
        self.assertEqual(r["alerts"][0]["days_until"], -31)
    def test_coverage_gaps(self):
        g = coverage_gaps(DATA["policies"], ["auto","home","life","health"])
        self.assertEqual(g["missing"], ["life"])
        self.assertEqual(g["in_register_not_on_checklist"], ["umbrella"])
        self.assertIn("not advice", g["note"])
    def test_claims(self):
        c = claim_summary(DATA["claims"], as_of="2026-01-31")
        self.assertEqual(c["by_status"], {"open":1,"closed":1})
        self.assertEqual(c["total_claimed"], 1500.0)
        self.assertEqual(c["total_paid"], 1300.0)
        self.assertEqual(c["paid_pct_of_claimed"], 86.7)
        open_claim = [x for x in c["claims"] if x["id"]=="SYN-1"][0]
        self.assertEqual(open_claim["days_open"], 30)
        closed = [x for x in c["claims"] if x["id"]=="SYN-2"][0]
        self.assertEqual(closed["days_open"], 30)

class TestCliAndTools(unittest.TestCase):
    def test_cli_demo_and_gaps(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out); self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["register"]["annual_premium_total"], 3600.0)
        code, out = run_cli(["gaps", str(ROOT/"examples"/"synthetic_policies.json"),
                             "--checklist","auto,life"])
        self.assertEqual(json.loads(out)["missing"], ["life"])
    def test_cli_error_exit_2(self):
        err = io.StringIO()
        with redirect_stderr(err): code = main(["register","/nope.json"])
        self.assertEqual(code, 2)
    def test_langchain_tools_plain(self):
        from insurance import langchain_tools as lt
        fn = lt.policy_register
        path = str(ROOT/"examples"/"synthetic_policies.json")
        out = fn.invoke({"path":path}) if hasattr(fn,"invoke") else fn(path)
        self.assertEqual(json.loads(out)["annual_premium_total"], 3600.0)
        self.assertIn("approval", lt.SYSTEM_PROMPT)
if __name__ == "__main__": unittest.main()
