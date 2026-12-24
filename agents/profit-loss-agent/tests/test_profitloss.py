import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from profitloss.breakdown import breakdown
from profitloss.breakeven import break_even
from profitloss.cli import main
from profitloss.compare import compare_periods
from profitloss.ingest import IngestError, load_dataset, parse_number
from profitloss.report import analyze, render_markdown
from profitloss.statement import build_statement, classify, parse_category_map

ROOT = Path(__file__).resolve().parent.parent


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


# Hand-checked fixture.
# Jan: rev 1000, cogs 400, opex 300 (rent 200 + payroll 100),
#      other_income 50, other_expense 20 -> gross 600, operating 300, net 330
# Feb: rev 1200, cogs 500, opex 350 (rent 200 + payroll 150),
#      other_income 50, other_expense 20 -> gross 700, operating 350, net 380
TXN = """date,amount,category,line_item,product,channel,quantity,timing
2026-01-10,600,revenue,Widget sales,Widget,online,12,accrual
2026-01-10,400,revenue,Plan sales,Plan,retail,4,accrual
2026-01-10,330,cogs,Widget cost,Widget,online,12,accrual
2026-01-10,70,cogs,Plan cost,Plan,retail,4,accrual
2026-01-28,200,opex,Rent,,,,cash
2026-01-28,100,opex,Payroll,,,,accrual
2026-01-28,50,other_income,Interest income,,,,cash
2026-01-28,20,other_expense,Loan interest,,,,cash
2026-02-10,720,revenue,Widget sales,Widget,online,12,accrual
2026-02-10,480,revenue,Plan sales,Plan,retail,4,accrual
2026-02-10,410,cogs,Widget cost,Widget,online,12,accrual
2026-02-10,90,cogs,Plan cost,Plan,retail,4,accrual
2026-02-28,200,opex,Rent,,,,cash
2026-02-28,150,opex,Payroll,,,,accrual
2026-02-28,50,other_income,Interest income,,,,cash
2026-02-28,20,other_expense,Loan interest,,,,cash
"""


class TestIngest(unittest.TestCase):
    def test_csv_mapping_and_synthetic_label(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "a.csv", "# SYNTHETIC SAMPLE\n" + TXN))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.mapping["category"], "category")
            self.assertEqual(ds.mapping["timing"], "timing")
            self.assertEqual(ds.row_count, 16)
            self.assertEqual(ds.coverage()["timing_values"],
                             {"accrual": 10, "cash": 6})

    def test_json_and_alias_headers(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.json", json.dumps({"transactions": [
                {"Date": "2026-01-01", "Amount": "$1,200.50",
                 "Type": "sales", "Account": "Widget sales",
                 "Basis": "cash"}]}))
            ds = load_dataset(path)
            self.assertEqual(ds.rows[0]["amount"], 1200.50)
            self.assertEqual(ds.rows[0]["line_item"], "Widget sales")
            stmt = build_statement(ds)
            self.assertEqual(stmt["statement"]["revenue"]["total"], 1200.50)

    def test_map_override_and_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "a.csv", "when,total_usd,kind\n2026-01-01,42,sales\n")
            ds = load_dataset(path, map_override="amount=total_usd,"
                              "date=when,category=kind")
            self.assertEqual(ds.rows[0]["amount"], 42.0)
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="amount=nope")
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="bogus=total_usd")
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))
            with self.assertRaises(IngestError):
                parse_category_map("Rent=bogus_group")

    def test_money_parsing(self):
        self.assertEqual(parse_number("$1,200.50"), 1200.50)
        self.assertEqual(parse_number("(50)"), -50.0)
        self.assertIsNone(parse_number("n/a"))


class TestStatement(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "t.csv", TXN))

    def tearDown(self):
        self.tmp.cleanup()

    def test_statement_math_and_margins(self):
        st = build_statement(self.ds, period="2026-01")["statement"]
        self.assertEqual(st["revenue"]["total"], 1000.0)
        self.assertEqual(st["cogs"]["total"], 400.0)
        self.assertEqual(st["gross_profit"], 600.0)
        self.assertEqual(st["gross_margin_pct"]["value"], 60.0)
        self.assertEqual(st["opex"]["total"], 300.0)
        self.assertEqual(st["operating_profit"], 300.0)
        self.assertEqual(st["operating_margin_pct"]["value"], 30.0)
        self.assertEqual(st["net_profit"], 330.0)
        self.assertEqual(st["net_margin_pct"]["value"], 33.0)
        rent = [ln for ln in st["opex"]["line_items"]
                if ln["line_item"] == "Rent"][0]
        self.assertEqual(rent["pct_of_revenue"], 20.0)

    def test_category_aliases_and_unclassified(self):
        self.assertEqual(classify("Rent"), "opex")
        self.assertEqual(classify("Cost of Goods Sold"), "cogs")
        self.assertIsNone(classify("Mystery Bucket"))
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "u.csv",
                "date,amount,category\n2026-01-01,100,revenue\n"
                "2026-01-02,999,Mystery Bucket\n"))
            stmt = build_statement(ds)
            # Unknown direction: excluded from net, named, never forced.
            self.assertEqual(stmt["statement"]["net_profit"], 100.0)
            self.assertEqual(stmt["unclassified"][0]["category"],
                             "Mystery Bucket")
            self.assertTrue(stmt["warnings"])
            fixed = build_statement(
                ds, category_overrides=parse_category_map(
                    "Mystery Bucket=opex"))
            self.assertEqual(fixed["statement"]["net_profit"], -899.0)

    def test_expenses_negative_ledger(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "n.csv",
                "date,amount,category\n2026-01-01,1000,revenue\n"
                "2026-01-02,-400,cogs\n2026-01-03,-300,opex\n"))
            st = build_statement(ds, expenses_negative=True)["statement"]
            self.assertEqual(st["net_profit"], 300.0)

    def test_cash_accrual_views_labeled(self):
        cash = build_statement(self.ds, period="2026-01", basis="cash")
        # Cash rows in Jan: rent 200, other income 50, other expense 20.
        self.assertEqual(cash["selection"]["rows_included"], 3)
        self.assertEqual(cash["statement"]["net_profit"], -170.0)
        self.assertIn("cash view", cash["selection"]["basis_label"])
        accrual = build_statement(self.ds, period="2026-01",
                                  basis="accrual")
        # Accrual rows: rev 1000, cogs 400, payroll 100 -> net 500.
        self.assertEqual(accrual["statement"]["net_profit"], 500.0)

    def test_missing_fields_unavailable_never_invented(self):
        with tempfile.TemporaryDirectory() as t:
            no_cat = load_dataset(write(t, "x.csv",
                                        "date,amount\n2026-01-01,10\n"))
            stmt = build_statement(no_cat)
            self.assertFalse(stmt["available"])
            self.assertIn("category", stmt["reason"])
            no_timing = load_dataset(write(t, "y.csv",
                "date,amount,category\n2026-01-01,10,revenue\n"))
            cash = build_statement(no_timing, basis="cash")
            self.assertFalse(cash["available"])
            self.assertIn("timing", cash["reason"])
            # Zero revenue -> margins unavailable, not 0%.
            only_opex = load_dataset(write(t, "z.csv",
                "date,amount,category\n2026-01-01,10,opex\n"))
            st = build_statement(only_opex)["statement"]
            self.assertFalse(st["net_margin_pct"]["available"])
            self.assertIsNone(st["net_margin_pct"]["value"])


class TestCompareBreakdownBreakeven(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "t.csv", TXN))

    def tearDown(self):
        self.tmp.cleanup()

    def test_variance_drivers_sum_to_net_change(self):
        cmp_ = compare_periods(self.ds, "2026-01", "2026-02")
        self.assertEqual(cmp_["net_profit"],
                         {"period_a": 330.0, "period_b": 380.0,
                          "delta": 50.0})
        # Drivers: rev +200, cogs -100, payroll -50, rest 0 -> +50.
        self.assertEqual(
            sum(d["contribution_to_net_change"]
                for d in cmp_["variance_drivers"]), 50.0)
        self.assertTrue(cmp_["reconciliation"]["matches"])
        top = cmp_["variance_drivers"][0]
        self.assertEqual((top["group"], top["line_item"]),
                         ("revenue", "Widget sales"))
        self.assertEqual(top["contribution_to_net_change"], 120.0)
        payroll = [d for d in cmp_["variance_drivers"]
                   if d["line_item"] == "Payroll"][0]
        self.assertEqual(payroll["contribution_to_net_change"], -50.0)
        self.assertEqual(cmp_["margins_pct"]["net"]["change_pp"], -1.33)

    def test_compare_defaults_and_single_period_refusal(self):
        cmp_ = compare_periods(self.ds)
        self.assertEqual((cmp_["period_a"], cmp_["period_b"]),
                         ("2026-01", "2026-02"))
        with tempfile.TemporaryDirectory() as t:
            one = load_dataset(write(t, "o.csv",
                "date,amount,category\n2026-01-01,10,revenue\n"))
            self.assertFalse(compare_periods(one)["available"])

    def test_breakdown_totals_reconcile(self):
        bd = breakdown(self.ds, by="product", period="2026-01")
        seg = {s["segment"]: s for s in bd["segments"]}
        self.assertEqual(seg["Widget"]["revenue"], 600.0)
        self.assertEqual(seg["Widget"]["gross_profit"], 270.0)
        self.assertEqual(seg["Widget"]["gross_margin_pct"], 45.0)
        self.assertEqual(seg["Plan"]["gross_margin_pct"], 82.5)
        # Untagged opex/other sits in unallocated, not spread by invention.
        self.assertEqual(seg["unallocated (no tag)"]["tagged_opex"], 300.0)
        self.assertFalse(bd["fully_allocated"])
        for group, rec in bd["reconciliation"].items():
            self.assertTrue(rec["matches"], group)
        self.assertEqual(
            sum(s["profit_after_tagged_opex"] for s in bd["segments"]),
            330.0)  # segment contributions sum to net profit
        chan = breakdown(self.ds, by="channel", period="2026-01")
        self.assertTrue(all(r["matches"]
                            for r in chan["reconciliation"].values()))

    def test_breakdown_missing_dimension_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "x.csv",
                "date,amount,category\n2026-01-01,10,revenue\n"))
            bd = breakdown(ds, by="product")
            self.assertFalse(bd["available"])
            self.assertIn("product", bd["reason"])

    def test_breakeven_explicit_math(self):
        be = break_even(price=50, variable_cost=30, fixed_costs=10000)
        self.assertEqual(be["contribution_per_unit"], 20.0)
        self.assertEqual(be["break_even_units"], 500.0)
        self.assertEqual(be["break_even_revenue"], 25000.0)
        self.assertEqual(be["contribution_margin_pct"], 40.0)

    def test_breakeven_derived_and_refusals(self):
        # Jan: rev 1000/16 units=62.50, cogs 400/16=25, fixed=300+20-50=270
        # units = 270/37.5 = 7.2, revenue = 450.
        be = break_even(ds=self.ds, period="2026-01")
        self.assertEqual(be["price_per_unit"], 62.5)
        self.assertEqual(be["variable_cost_per_unit"], 25.0)
        self.assertEqual(be["fixed_costs"], 270.0)
        self.assertEqual(be["break_even_units"], 7.2)
        self.assertEqual(be["break_even_units_whole"], 8)
        self.assertEqual(be["break_even_revenue"], 450.0)
        self.assertIn("derived", be["input_sources"]["price"])
        # Price <= variable cost: no break-even, stated plainly.
        bad = break_even(price=20, variable_cost=30, fixed_costs=100)
        self.assertFalse(bad["available"])
        self.assertIn("no break-even", bad["reason"])
        # No quantity and no explicit inputs: unavailable, not invented.
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "x.csv",
                "date,amount,category\n2026-01-01,10,revenue\n"))
            self.assertFalse(break_even(ds=ds)["available"])


class TestReportCliDemo(unittest.TestCase):
    def test_report_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "t.csv", TXN))
            md = render_markdown(analyze(ds))
            self.assertIn("## P&L statement", md)
            self.assertIn("variance drivers", md)
            self.assertIn("Break-even", md)
            json.dumps(analyze(ds), default=str)  # serializable

    def test_cli_subcommands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "t.csv", TXN)
            for argv in (["build", path], ["build", path, "--period",
                                           "2026-01", "--basis", "cash"],
                         ["compare", path], ["breakdown", path, "--by",
                                              "channel"],
                         ["breakeven", path],
                         ["breakeven", "--price", "50",
                          "--variable-cost", "30", "--fixed-costs", "1000"]):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(argv), 0, argv)
                json.loads(out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["report", path]), 0)
            self.assertIn("# Profit & loss report", out.getvalue())
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["build", "/nope/missing.csv"]), 2)
            self.assertIn("error:", err.getvalue())
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["breakeven"]), 2)

    def test_demo_on_labeled_synthetic_example(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["demo"]), 0)
        demo = json.loads(out.getvalue())
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertTrue(demo["coverage"]["synthetic_sample"])
        self.assertEqual(demo["headline"]["revenue"], 95712.0)
        self.assertEqual(demo["headline"]["net_profit"], 5764.82)
        self.assertTrue(
            demo["comparison_last_two_months"]["reconciliation"]["matches"])
        self.assertTrue(demo["break_even_derived"]["available"])

    def test_langchain_tools_plain_functions(self):
        from profitloss import langchain_tools as lt
        self.assertEqual(len(lt.TOOLS), 4)
        self.assertIn("unavailable", lt.SYSTEM_PROMPT)
        self.assertIn("never a profit promise", lt.SYSTEM_PROMPT)
        path = str(ROOT / "examples" / "synthetic_transactions.csv")

        def call(fn, **kw):
            return fn.invoke(kw) if hasattr(fn, "invoke") else fn(**kw)

        stmt = json.loads(call(lt.profit_loss_statement, path=path))
        self.assertGreater(stmt["statement"]["revenue"]["total"], 0)
        be = json.loads(call(lt.break_even_analysis, price=50.0,
                             variable_cost=30.0, fixed_costs=10000.0))
        self.assertEqual(be["break_even_units"], 500.0)


if __name__ == "__main__":
    unittest.main()
