import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from realestate.cli import main
from realestate.compare import (investment_metrics, rent_vs_buy,
                                savings_plan, score_properties)
from realestate.mortgage import amortisation_schedule, monthly_payment
ROOT = Path(__file__).resolve().parent.parent
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf): code = main(args)
    return code, buf.getvalue()

class TestMortgage(unittest.TestCase):
    def test_zero_rate(self):
        self.assertAlmostEqual(monthly_payment(120000, 0, 10), 1000.0)
        m = amortisation_schedule(120000, 0, 10)
        self.assertEqual(m["total_interest"], 0.0); self.assertEqual(m["payoff_months"], 120)
        self.assertEqual(m["schedule"][-1]["balance"], 0.0)
    def test_known_payment(self):
        # 12000 at 12%/yr, 1y: 1066.185.../mo
        self.assertAlmostEqual(monthly_payment(12000, 12, 1), 1066.19, places=2)
        m = amortisation_schedule(12000, 12, 1)
        self.assertAlmostEqual(m["total_interest"], 794.22, delta=0.05)
        self.assertEqual(m["schedule"][0]["interest"], 120.0)
    def test_extra_principal_shortens(self):
        base = amortisation_schedule(120000, 6, 30)
        extra = amortisation_schedule(120000, 6, 30, extra_monthly=500)
        self.assertLess(extra["payoff_months"], base["payoff_months"])
        self.assertLess(extra["total_interest"], base["total_interest"])
    def test_invalid(self):
        with self.assertRaises(ValueError): monthly_payment(0, 5, 30)
        with self.assertRaises(ValueError): monthly_payment(1000, -1, 30)

class TestCompare(unittest.TestCase):
    def test_rent_vs_buy_echoes_assumptions(self):
        r = rent_vs_buy(500000, 100000, 6.5, 30, 1, 100)
        self.assertEqual(r["cheaper_on_these_assumptions"], "rent")
        self.assertEqual(r["rent_total_cost"], 1200.0)
        self.assertEqual(r["assumptions"]["monthly_rent"], 100)
    def test_investment_metrics(self):
        m = investment_metrics(200000, 1500, vacancy_pct=5, annual_expenses=6000,
                               down_payment=40000, annual_rate_pct=0, mortgage_years=20)
        self.assertEqual(m["noi"], 11100.0); self.assertEqual(m["cap_rate_pct"], 5.55)
        self.assertEqual(m["annual_cash_flow"], 3100.0)
        self.assertEqual(m["cash_on_cash_pct"], 7.75)
    def test_investment_missing_loan_unavailable(self):
        m = investment_metrics(200000, 1500)
        self.assertFalse(m["cash_on_cash_pct"]["available"])
        self.assertIsNone(m["cash_on_cash_pct"]["value"])
    def test_savings_both_directions(self):
        s = savings_plan(20000, saved=5000, monthly_contribution=500,
                         start_date="2026-01-01")
        self.assertEqual(s["months_needed"], 30)
        self.assertEqual(s["projected_date"], "2028-07-01")
        s2 = savings_plan(20000, saved=5000, months=10)
        self.assertEqual(s2["monthly_needed"], 1500.0)
        self.assertFalse(savings_plan(20000)["monthly_needed"]["available"])
    def test_scoring_weighted_and_missing(self):
        r = score_properties(
            [{"name":"A","scores":{"price":8,"location":6}},
             {"name":"B","scores":{"price":6,"location":9}},
             {"name":"C","scores":{"price":10}}],
            {"price":2,"location":1})
        self.assertEqual(r["ranked"][0]["name"], "C")  # 10.0 but 66.7% coverage
        self.assertEqual(r["ranked"][0]["coverage_pct"], 66.7)
        self.assertEqual(r["ranked"][0]["missing_criteria"], ["location"])
        a = [x for x in r["ranked"] if x["name"]=="A"][0]
        self.assertEqual(a["weighted_score"], 7.33)

class TestCliAndTools(unittest.TestCase):
    def test_cli_demo_and_mortgage(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out); self.assertIn("SYNTHETIC", d["data_label"])
        code, out = run_cli(["mortgage","--principal","12000","--rate","12","--years","1"])
        self.assertEqual(json.loads(out)["monthly_payment"], 1066.19)
        code, out = run_cli(["score", str(ROOT/"examples"/"synthetic_properties.json")])
        self.assertEqual(code, 0); self.assertIn("SYNTHETIC", json.loads(out)["data_label"])
    def test_cli_error_exit_2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["mortgage","--principal","-5","--rate","6","--years","30"])
        self.assertEqual(code, 2); self.assertIn("error:", err.getvalue())
    def test_langchain_tools_plain(self):
        from realestate import langchain_tools as lt
        fn = lt.mortgage_summary
        out = fn.invoke({"principal":12000,"annual_rate_pct":12,"years":1}) if hasattr(fn,"invoke") else fn(12000,12,1)
        self.assertEqual(json.loads(out)["monthly_payment"], 1066.19)
        self.assertIn("approval", lt.SYSTEM_PROMPT)
if __name__ == "__main__": unittest.main()
