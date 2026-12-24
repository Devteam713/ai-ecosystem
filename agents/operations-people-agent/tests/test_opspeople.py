import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from opspeople.cli import main
from opspeople.headcount import headcount_plan, org_cost_summary
from opspeople.ingest import IngestError, load_json, load_rows, parse_number
from opspeople.inventory import inventory_analysis
from opspeople.pto import pto_conflicts
from opspeople.report import render_markdown
from opspeople.sop import create_run, sop_status
from opspeople.vendors import vendor_scorecard

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


class TestInventory(unittest.TestCase):
    def test_reorder_eoq_hand_checked(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "i.csv",
                                 "sku,on_hand,daily_demand,lead_time_days,"
                                 "safety_stock,unit_cost,ordering_cost,"
                                 "holding_cost_per_unit_year\n"
                                 "A,40,10,5,20,10,50,2\n"))
            item = inventory_analysis(ds)["items"][0]
            self.assertEqual(item["reorder_point"], 70.0)  # 10*5+20
            self.assertAlmostEqual(item["eoq"],
                                   round(math.sqrt(2 * 3650 * 50 / 2), 2))
            self.assertEqual(item["days_of_cover"], 4.0)
            self.assertEqual(item["status"], "below_reorder_point")

    def test_derived_safety_and_holding_rate(self):
        ds = load_rows(EX / "synthetic_inventory.csv")
        items = {i["sku"]: i for i in inventory_analysis(ds)["items"]}
        self.assertTrue(ds.synthetic)
        # 1.65*2*sqrt(7) = 8.73; reorder 5*7+8.73; holding .2*20=4
        self.assertEqual(items["SKU-002"]["safety_stock"], 8.73)
        self.assertEqual(items["SKU-002"]["reorder_point"], 43.73)
        self.assertEqual(items["SKU-002"]["eoq"], 191.05)
        self.assertEqual(items["SKU-002"]["status"], "ok")
        # annual-only demand: 730/365 = 2/day, reorder 2*10+15
        self.assertEqual(items["SKU-003"]["reorder_point"], 35.0)
        self.assertIsNone(items["SKU-003"]["eoq"])

    def test_missing_inputs_unavailable_never_invented(self):
        ds = load_rows(EX / "synthetic_inventory.csv")
        item = [i for i in inventory_analysis(ds)["items"]
                if i["sku"] == "SKU-005"][0]
        self.assertIsNone(item["reorder_point"])
        self.assertIsNone(item["eoq"])
        self.assertEqual(item["status"], "unknown")
        for key in ("reorder_point", "eoq", "days_of_cover"):
            self.assertIn(key, item["unavailable"])


class TestVendors(unittest.TestCase):
    def test_scorecard_math_and_renormalization(self):
        result = vendor_scorecard(load_rows(EX / "synthetic_vendors.csv"))
        by = {v["vendor"]: v for v in result["vendors"]}
        # Alpha: .4*92 + .4*98 + .2*98 = 95.6
        self.assertEqual(by["Alpha Supply"]["score"], 95.6)
        self.assertEqual(by["Alpha Supply"]["defect_rate_pct"], 2.0)
        # Gamma: no fill rate -> (40*95 + 40*99)/80 = 97, flagged
        self.assertEqual(by["Gamma Goods"]["score"], 97.0)
        self.assertTrue(by["Gamma Goods"]["weights_renormalized"])
        self.assertIsNone(by["Delta Unknown"]["score"])
        self.assertIn("Delta Unknown", result["unranked"])
        self.assertEqual(result["ranking"][0]["vendor"], "Gamma Goods")

    def test_fraction_percents_accepted(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "v.csv",
                                 "vendor,on_time_pct,defect_rate_pct,"
                                 "fill_rate_pct\nV,0.9,0.05,0.95\n"))
            v = vendor_scorecard(ds)["vendors"][0]
            self.assertEqual(v["on_time_pct"], 90.0)
            self.assertEqual(v["quality_pct"], 95.0)


class TestSop(unittest.TestCase):
    def test_create_run_offsets(self):
        run = create_run(load_json(EX / "synthetic_sop_template.json"),
                         start="2027-01-04", run_id="r1")
        self.assertEqual([t["due"] for t in run["tasks"]],
                         ["2027-01-04", "2027-01-05", "2027-01-07",
                          "2027-01-11"])
        self.assertTrue(all(not t["done"] for t in run["tasks"]))

    def test_status_completion_blocked_overdue(self):
        result = sop_status(load_json(EX / "synthetic_sop_runs.json"),
                            as_of="2027-01-10")
        self.assertTrue(result["synthetic_sample"])
        self.assertEqual(result["totals"]["completion_pct"], 66.67)
        self.assertEqual(result["totals"]["blocked"], 1)
        self.assertEqual(result["runs"][0]["overdue_tasks"], ["t3"])
        self.assertTrue(result["runs"][1]["complete"])

    def test_overdue_unavailable_without_as_of(self):
        result = sop_status(load_json(EX / "synthetic_sop_runs.json"))
        self.assertIsNone(result["totals"]["overdue"])
        self.assertIn("overdue_unavailable_reason", result)
        with self.assertRaises(IngestError):
            sop_status({"nope": []})


class TestHeadcountOrg(unittest.TestCase):
    def test_plan_timeline_vs_budget(self):
        plan = headcount_plan(load_rows(EX / "synthetic_headcount.csv"),
                              budget=450000, horizon_months=12)
        self.assertEqual(plan["totals"]["planned_headcount"], 7.0)
        self.assertEqual(plan["totals"]["annual_salary_total"], 440000.0)
        self.assertEqual(plan["totals"]["loaded_annual_total"], 545000.0)
        tl = plan["timeline"]
        self.assertEqual(tl["months"][0]["monthly_run_rate"], 10000.0)
        self.assertEqual(tl["months"][-1]["cumulative_headcount"], 7.0)
        self.assertEqual(tl["total_cost_over_horizon"], 477666.67)
        self.assertFalse(tl["budget"]["within_budget"])
        self.assertEqual(
            tl["budget"]["first_month_cumulative_exceeds_budget"], "2027-12")

    def test_no_budget_no_load_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_rows(write(t, "h.csv",
                                 "role,department,headcount,annual_salary,"
                                 "start_month\nDev,Eng,1,100000,2027-01\n"))
            plan = headcount_plan(ds)
            self.assertFalse(plan["totals"]["loaded_annual_total"]
                             ["available"])
            self.assertFalse(plan["timeline"]["budget"]["available"])
            self.assertTrue(plan["timeline"]["months"][0]
                            ["run_rate_includes_salary_only_roles"])
            org = org_cost_summary(ds)
            self.assertFalse(org["totals"]["loaded_annual_total"]
                             ["available"])
            self.assertIn("salary-only", org["totals"]["org_annual_total"]
                          ["basis"])

    def test_org_summary_with_other_costs(self):
        org = org_cost_summary(load_rows(EX / "synthetic_headcount.csv"),
                               load_rows(EX / "synthetic_other_costs.csv"))
        ops = [d for d in org["departments"]
               if d["department"] == "Operations"][0]
        self.assertEqual(ops["loaded_annual_total"], 337500.0)
        self.assertEqual(ops["share_of_salary_pct"], 61.36)
        self.assertEqual(org["totals"]["other_costs"]["annual_total"],
                         42000.0)  # 12000 + 2000*12 + 6000
        self.assertEqual(org["totals"]["org_annual_total"]["value"], 587000.0)


class TestPto(unittest.TestCase):
    def test_conflicts_from_calendar(self):
        result = pto_conflicts(load_json(EX / "synthetic_calendar.json"))
        self.assertTrue(result["synthetic_sample"])
        self.assertEqual(result["conflict_count"], 2)
        self.assertEqual([c["date"] for c in result["conflicts"]],
                         ["2027-02-03", "2027-02-04"])
        self.assertTrue(all(c["present"] == 2 for c in result["conflicts"]))

    def test_no_roster_or_minimum_no_conflict_claim(self):
        data = {"pto": [{"employee": "A", "team": "Ops",
                         "start": "2027-02-01", "end": "2027-02-02"},
                        {"employee": "B", "team": "Ops",
                         "start": "2027-02-02", "end": "2027-02-03"}]}
        result = pto_conflicts(data)
        self.assertEqual(result["conflict_count"], 0)
        self.assertEqual(len(result["overlap_days"]), 1)
        self.assertFalse(result["coverage_available_by_team"]["Ops"])
        self.assertTrue(result["unavailable_reasons"])

    def test_bad_entries_reported_not_fatal(self):
        data = {"employees": [{"name": "A", "team": "Ops"}],
                "min_coverage": {"Ops": 1},
                "pto": [{"employee": "A", "start": "2027-02-05",
                         "end": "2027-02-01"},
                        {"employee": "A", "start": "2027-02-01",
                         "end": "2027-02-01"}]}
        result = pto_conflicts(data)
        self.assertEqual(len(result["coverage"]["entry_errors"]), 1)
        self.assertEqual(result["conflict_count"], 1)  # present 0 < min 1


class TestCliAndTools(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_every_subcommand_and_exit_codes(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertIn("SYNTHETIC", json.loads(out)["data_label"])
        for argv in (["inventory", str(EX / "synthetic_inventory.csv")],
                     ["vendors", str(EX / "synthetic_vendors.csv")],
                     ["sop-status", str(EX / "synthetic_sop_runs.json"),
                      "--as-of", "2027-01-10"],
                     ["sop-run", str(EX / "synthetic_sop_template.json"),
                      "--start", "2027-01-04"],
                     ["headcount", str(EX / "synthetic_headcount.csv"),
                      "--budget", "450000"],
                     ["pto", str(EX / "synthetic_calendar.json")],
                     ["org", str(EX / "synthetic_headcount.csv"),
                      "--other-costs",
                      str(EX / "synthetic_other_costs.csv")]):
            code, out, err = self.run_cli(argv)
            self.assertEqual(code, 0, (argv, err))
            json.loads(out)
        code, out, _ = self.run_cli(
            ["report", "--inventory", str(EX / "synthetic_inventory.csv")])
        self.assertEqual(code, 0)
        self.assertIn("SYNTHETIC", out)
        self.assertIn("Unavailable: no input file", out)  # other sections
        code, _, err = self.run_cli(["inventory", "/nope/missing.csv"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_report_and_langchain_tools(self):
        md = render_markdown({"inventory": inventory_analysis(
            load_rows(EX / "synthetic_inventory.csv"))})
        self.assertIn("SKU-001", md)
        self.assertIn("not payroll", md)
        from opspeople import langchain_tools as lt
        self.assertEqual(len(lt.TOOLS), 6)
        self.assertIn("no HR", lt.SYSTEM_PROMPT)
        # Plain-function path (or tool objects) - call the underlying
        # functions via module globals before wrapping is not possible, so
        # accept either: StructuredTool has .invoke, function is callable.
        fn = lt.inventory_analysis
        text = fn.invoke({"path": str(EX / "synthetic_inventory.csv")}) \
            if hasattr(fn, "invoke") else \
            fn(str(EX / "synthetic_inventory.csv"))
        self.assertIn("SKU-001", text)

    def test_parse_number(self):
        self.assertEqual(parse_number("$1,200.50"), 1200.50)
        self.assertEqual(parse_number("(50)"), -50.0)
        self.assertIsNone(parse_number("n/a"))


if __name__ == "__main__":
    unittest.main()
