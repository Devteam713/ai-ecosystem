import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cfofinance.alerts import alerts
from cfofinance.cli import main
from cfofinance.forecast import forecast_13_week, parse_one_offs
from cfofinance.ingest import IngestError, load_dataset, parse_number
from cfofinance.langchain_tools import TOOLS, analyze_financials
from cfofinance.report import analyze, render_markdown
from cfofinance.runway import burn_and_runway
from cfofinance.statements import balance_sheet, cash_flow, profit_and_loss
from cfofinance.unit_economics import break_even, unit_economics
from cfofinance.variance import budget_variance

ROOT = Path(__file__).resolve().parent.parent


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


# Hand-checked fixture. Jan: gross 400 (40%), op income 100,
# net 100-50-20-10+0 = 20. Feb: gross 420 (35%), op 100, net 30.
# Mar: gross 330 (30%), op 0, net -70. Cash 5000 -> 4100.
WIDE = """period,revenue,cogs,opex,depreciation_amortization,interest_expense,tax_expense,other_income,cash,current_assets,total_assets,current_liabilities,total_liabilities,equity,operating_cash_flow,investing_cash_flow,financing_cash_flow,capex,budget_revenue,budget_cogs,budget_opex,units_sold,customers,new_customers,marketing_spend,fixed_costs,price_per_unit,variable_cost_per_unit,churn_rate_pct
2026-01,1000,600,300,50,20,10,0,5000,3000,10000,1500,4000,6000,-100,-50,0,50,1100,550,280,100,50,10,200,250,10,6,5
2026-02,1200,780,320,50,20,0,0,4600,2800,9800,1400,3900,5900,-300,-50,0,50,1150,700,300,120,55,5,150,260,10,6.5,5
2026-03,1100,770,330,50,20,0,0,4100,2500,9500,1300,3800,5700,-450,-50,0,50,1200,720,310,110,58,4,120,270,10,7,5
"""


class TestIngest(unittest.TestCase):
    def test_wide_synthetic_label_and_aliases(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", "# SYNTHETIC SAMPLE\n" + WIDE))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.shape, "wide")
            self.assertEqual([r["period"] for r in ds.periods],
                             ["2026-01", "2026-02", "2026-03"])
            self.assertIn("accounts_receivable",
                          ds.coverage()["fields_missing"])
            ds2 = load_dataset(write(
                t, "b.csv",
                "Month,Total Revenue,Cost of Goods Sold,Operating Expenses\n"
                "Jan 2026,\"$1,000\",600,300\n"))
            self.assertEqual(ds2.periods[0]["period"], "2026-01")
            self.assertEqual(ds2.periods[0]["revenue"], 1000.0)

    def test_long_format_pivot_with_budget(self):
        ds = load_dataset(ROOT / "examples" / "synthetic_long_format.csv")
        self.assertEqual(ds.shape, "long")
        self.assertTrue(ds.synthetic)
        jun = ds.periods[-1]
        self.assertEqual(jun["revenue"], 110000.0)
        self.assertEqual(jun["budget_revenue"], 108000.0)
        self.assertEqual(jun["cash"], 231000.0)

    def test_json_and_errors_and_money(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.json", json.dumps({"synthetic": True,
                         "records": [{"period": "2026-01", "revenue": 10,
                                      "cogs": 4, "opex": 2}]}))
            ds = load_dataset(path)
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.periods[0]["revenue"], 10.0)
            with self.assertRaises(IngestError):
                load_dataset(write(t, "x.csv", "foo,bar\n1,2\n"))
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))
        self.assertEqual(parse_number("$1,200.50"), 1200.50)
        self.assertEqual(parse_number("(50)"), -50.0)
        self.assertIsNone(parse_number("n/a"))


class TestStatements(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "w.csv", WIDE))

    def tearDown(self):
        self.tmp.cleanup()

    def test_pnl_math(self):
        pnl = profit_and_loss(self.ds)
        jan, mar = pnl["periods"][0], pnl["periods"][-1]
        self.assertEqual((jan["gross_profit"], jan["gross_margin_pct"]),
                         (400.0, 40.0))
        self.assertEqual(jan["net_income"]["value"], 20.0)
        self.assertEqual(mar["net_income"]["value"], -70.0)
        self.assertEqual(pnl["totals"]["revenue"], 3300.0)
        self.assertEqual(pnl["totals"]["net_income"], -20.0)

    def test_net_income_unavailable_without_optional_lines(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "x.csv",
                "period,revenue,cogs,opex\n2026-01,1000,600,300\n"))
            row = profit_and_loss(ds)["periods"][0]
            self.assertFalse(row["net_income"]["available"])
            self.assertIn("depreciation_amortization",
                          row["net_income"]["reason"])
            row2 = profit_and_loss(ds, assume_zero_optional=True)["periods"][0]
            self.assertEqual(row2["net_income"]["value"], 100.0)
            self.assertIn("tax_expense", row2["net_income"]["assumed_zero"])

    def test_balance_sheet_ratios_and_identity(self):
        bs = balance_sheet(self.ds)
        self.assertEqual(bs["period"], "2026-03")
        self.assertEqual(bs["working_capital"], 1200.0)   # 2500-1300
        self.assertAlmostEqual(bs["current_ratio"], 2500 / 1300, places=3)
        self.assertTrue(bs["accounting_identity_difference"]["balanced"])
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "u.csv",
                "period,cash,total_assets,total_liabilities,equity\n"
                "2026-01,100,1000,400,500\n"))  # 1000 != 900
            ident = balance_sheet(ds)["accounting_identity_difference"]
            self.assertEqual(ident["value"], 100.0)
            self.assertFalse(ident["balanced"])

    def test_cash_flow_fcf_and_unavailable(self):
        cf = cash_flow(self.ds)
        jan = cf["periods"][0]
        self.assertEqual(jan["free_cash_flow"]["value"], -150.0)
        self.assertEqual(jan["net_change_in_cash"]["value"], -150.0)
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "x.csv",
                "period,operating_cash_flow,investing_cash_flow\n"
                "2026-01,100,-40\n"))
            row = cash_flow(ds)["periods"][0]
            self.assertFalse(row["free_cash_flow"]["available"])
            self.assertFalse(row["net_change_in_cash"]["available"])


class TestRunwayVarianceUnits(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "w.csv", WIDE))

    def tearDown(self):
        self.tmp.cleanup()

    def test_burn_and_runway_bases(self):
        rw = burn_and_runway(self.ds, window=3)
        # net change: -150, -350, -500 -> avg burn 1000/3
        self.assertAlmostEqual(rw["monthly_net_cash_burn"]["value"],
                               1000 / 3, places=2)
        # runway = 4100 / (1000/3) = 12.3 months
        self.assertAlmostEqual(rw["runway_months_net_cash"]["value"],
                               12.3, places=2)
        # operating burn: (100+300+450)/3; P&L burn: -(20+30-70)/3
        self.assertAlmostEqual(rw["monthly_operating_burn"]["value"],
                               850 / 3, places=2)
        self.assertAlmostEqual(rw["monthly_pnl_burn"]["value"],
                               20 / 3, places=2)

    def test_not_burning_is_not_a_fake_runway(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "p.csv",
                "period,cash,operating_cash_flow,investing_cash_flow,"
                "financing_cash_flow\n2026-01,1000,200,-50,0\n"))
            rw = burn_and_runway(ds)
            self.assertTrue(rw["runway_months_net_cash"]["not_burning"])
            self.assertIsNone(rw["runway_months_net_cash"]["value"])

    def test_budget_variance_direction_and_sources(self):
        var = budget_variance(self.ds)
        jan = var["periods"][0]
        self.assertEqual(jan["revenue"]["variance"], -100.0)
        self.assertFalse(jan["revenue"]["favorable"])   # below budget
        self.assertFalse(jan["cogs"]["favorable"])      # above budget
        self.assertEqual(var["totals"]["revenue"]["actual"], 3300.0)
        with tempfile.TemporaryDirectory() as t:
            actual = load_dataset(write(
                t, "a.csv", "period,revenue,opex\n2026-01,900,250\n"))
            budget = load_dataset(write(
                t, "b.csv", "period,revenue,opex\n2026-01,1000,300\n"))
            v2 = budget_variance(actual, budget)
            self.assertTrue(v2["periods"][0]["opex"]["favorable"])
            self.assertFalse(budget_variance(actual)["available"])

    def test_unit_economics_and_ltv_gate(self):
        ue = unit_economics(self.ds)
        self.assertEqual(ue["revenue_per_unit"]["value"], 10.0)  # 3300/330
        # CAC: spend 470 / new customers 19
        self.assertAlmostEqual(ue["cac"]["value"], 470 / 19, places=2)
        # GP/customer/period avg: 400/50, 420/55, 330/58 -> /0.05 churn
        gp = (400 / 50 + 420 / 55 + 330 / 58) / 3
        self.assertAlmostEqual(ue["ltv_gross_profit"]["value"],
                               gp / 0.05, places=1)
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "n.csv",
                "period,revenue,cogs,customers,units_sold\n"
                "2026-01,1000,600,50,100\n"))
            ue2 = unit_economics(ds)
            self.assertFalse(ue2["ltv_gross_profit"]["available"])
            self.assertIn("churn", ue2["ltv_gross_profit"]["reason"])
            self.assertFalse(ue2["cac"]["available"])

    def test_break_even(self):
        be = break_even(self.ds)  # Mar: fixed 270, contrib 10-7=3
        self.assertEqual(be["break_even_units"], 90.0)
        self.assertEqual(be["break_even_revenue"], 900.0)
        self.assertAlmostEqual(be["margin_of_safety_pct"],
                               (1100 - 900) / 1100 * 100, places=2)
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(
                t, "z.csv",
                "period,revenue,cogs,opex\n2026-01,100,60,30\n"))
            self.assertFalse(break_even(ds)["available"])
            ds2 = load_dataset(write(
                t, "z2.csv",
                "period,fixed_costs,price_per_unit,variable_cost_per_unit\n"
                "2026-01,100,5,6\n"))
            self.assertIsNone(break_even(ds2)["break_even_units"])


class TestForecastAlertsCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = write(self.tmp.name, "w.csv", WIDE)
        self.ds = load_dataset(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_forecast13_explicit_math_and_one_offs(self):
        fc = forecast_13_week(starting_cash=1300, weekly_inflow=100,
                              weekly_outflow=150,
                              one_offs=parse_one_offs("2:-50"))
        # net -50/wk, extra -50 in week 2: 1300 - 13*50 - 50 = 600
        self.assertEqual(fc["ending_cash_week_13"], 600.0)
        self.assertEqual(fc["weeks"][1]["ending_cash"], 1150.0)
        self.assertIsNone(fc["first_negative_week"])
        self.assertTrue(fc["estimate"])
        fc2 = forecast_13_week(starting_cash=100, weekly_inflow=0,
                               weekly_outflow=60)
        self.assertEqual(fc2["first_negative_week"], 2)
        with self.assertRaises(ValueError):
            parse_one_offs("14:100")
        with self.assertRaises(ValueError):
            forecast_13_week()  # nothing to derive from

    def test_forecast13_derived_assumptions_stated(self):
        fc = forecast_13_week(self.ds, window=3)
        self.assertEqual(fc["starting_cash"], 4100.0)
        joined = " ".join(fc["assumptions"])
        self.assertIn("revenue proxy", joined)
        self.assertIn("accrual proxy", joined)
        self.assertEqual(len(fc["weeks"]), 13)
        self.assertLess(fc["sensitivity_inflow"]
                        ["minus_10pct_ending_cash"],
                        fc["sensitivity_inflow"]["plus_10pct_ending_cash"])

    def test_alerts_fire_and_checks_not_run(self):
        al = alerts(self.ds, runway_warn_months=18)
        codes = {a["code"] for a in al["alerts"]}
        # runway 12.3 < 18 warn; margin 30% vs prior avg 37.5% = 7.5pp;
        # revenue fell Mar; FCF negative; cogs/opex unfavorable >10% totals?
        self.assertIn("low_runway", codes)
        self.assertIn("margin_compression", codes)
        self.assertIn("revenue_decline", codes)
        self.assertIn("negative_free_cash_flow", codes)
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "m.csv",
                                    "period,revenue\n2026-01,100\n"))
            al2 = alerts(ds)
            self.assertEqual(al2["alert_count"], 0)
            self.assertTrue(al2["checks_not_run"])

    def test_cli_subcommands_demo_and_errors(self):
        for cmd in (["analyze", self.path], ["statements", self.path],
                    ["runway", self.path], ["variance", self.path],
                    ["unit-economics", self.path],
                    ["break-even", self.path],
                    ["forecast13", self.path], ["alerts", self.path],
                    ["demo"]):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(cmd), 0, cmd)
            json.loads(buf.getvalue())
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertTrue(demo["coverage"]["synthetic_sample"])
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(["analyze", "/nope/missing.csv"]), 2)
        self.assertIn("error:", err.getvalue())

    def test_report_markdown_and_langchain_tools(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "s.csv", "# SYNTHETIC SAMPLE\n" + WIDE)
            md = render_markdown(analyze(load_dataset(path)))
            self.assertIn("SYNTHETIC SAMPLE DATA", md)
            self.assertIn("13-week cash forecast (estimate)", md)
            out = json.loads(analyze_financials(path)) \
                if not hasattr(analyze_financials, "invoke") else \
                json.loads(analyze_financials.invoke({"path": path}))
            self.assertIn("burn_and_runway", out)
            self.assertEqual(len(TOOLS), 4)


if __name__ == "__main__":
    unittest.main()
