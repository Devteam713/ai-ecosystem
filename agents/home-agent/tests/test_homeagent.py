import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from homeagent.chores import chore_schedule, completion_summary
from homeagent.cli import main
from homeagent.ingest import HomeError, load_home, validate
from homeagent.inventory import inventory_summary, warranty_register
from homeagent.langchain_tools import TOOLS, home_summary
from homeagent.report import render_markdown, summarize
from homeagent.schedule import bills_summary, maintenance_schedule

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)

def demo_data():
    return load_home(ROOT / "examples" / "synthetic_home.json")

def run_cli(args):
    buf, err = io.StringIO(), io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err):
        code = main(args)
    return code, buf.getvalue(), err.getvalue()

class TestInventory(unittest.TestCase):
    def test_totals_and_masking(self):
        inv = inventory_summary(demo_data(), AS_OF)
        self.assertEqual(inv["known_value_subtotal"], 4550.0)
        self.assertFalse(inv["total_value"]["available"])  # drill unvalued
        self.assertEqual(inv["value_by_room"]["living room"], 1850.0)
        blob = json.dumps(inv)
        self.assertNotIn("SN-FRIDGE-000111", blob)
        self.assertIn("0111", blob)

    def test_room_filter_and_complete_total(self):
        inv = inventory_summary(demo_data(), AS_OF, room="kitchen")
        self.assertEqual(inv["item_count"], 1)
        self.assertEqual(inv["total_value"], 1800.0)

    def test_warranty_register_merges_sources(self):
        w = warranty_register(demo_data(), AS_OF, window_days=30)
        self.assertEqual(w["counts"], {"expired": 1, "expiring_soon": 2,
                                       "active": 1})
        sources = {e["item"]: e["source"] for e in w["warranties"]}
        self.assertEqual(sources["Synthetic HVAC system"], "warranties")
        self.assertEqual(sources["Synthetic Refrigerator"], "inventory")
        alerts = warranty_register(demo_data(), AS_OF, alerts_only=True)
        self.assertEqual(len(alerts["warranties"]), 3)

class TestSchedule(unittest.TestCase):
    def test_maintenance_statuses(self):
        m = maintenance_schedule(demo_data(), AS_OF)
        self.assertEqual(m["counts"], {"overdue": 1, "due_soon": 1,
                                       "ok": 1, "unavailable": 1})
        by = {t["task"]: t for t in m["tasks"]}
        self.assertEqual(by["Replace HVAC filter"]["next_due"],
                         "2026-12-24")
        self.assertEqual(by["Clean gutters"]["status"], "overdue")

    def test_bills_monthly_total_and_alerts(self):
        b = bills_summary(demo_data(), AS_OF, window_days=14)
        self.assertEqual(b["monthly_total"], 355.0)
        self.assertEqual(b["annualized_monthly_total"], 4260.0)
        by = {x["name"]: x for x in b["bills"]}
        self.assertEqual(by["Streaming (synthetic)"]["status"], "overdue")
        self.assertEqual(by["Electric (synthetic)"]["next_due"],
                         "2026-12-28")
        self.assertEqual(by["Internet (synthetic)"]["next_due"],
                         "2027-01-05")
        self.assertEqual(
            by["Home insurance (synthetic)"]["monthly_equivalent"], 100.0)
        self.assertNotIn("ACCT-555000111", json.dumps(b))

    def test_bill_due_day_clamps_month_end(self):
        data = validate({"bills": [{"name": "Rent", "amount": 1000,
                                    "frequency": "monthly",
                                    "due_day": 31}]})
        b = bills_summary(data, date(2027, 2, 1))
        self.assertEqual(b["bills"][0]["next_due"], "2027-02-28")

    def test_bill_missing_amount_total_unavailable(self):
        data = validate({"bills": [
            {"name": "Known", "amount": 50, "frequency": "monthly",
             "due_day": 1},
            {"name": "Mystery", "frequency": "monthly", "due_day": 2}]})
        b = bills_summary(data, AS_OF)
        self.assertFalse(b["monthly_total"]["available"])
        self.assertEqual(b["known_monthly_subtotal"], 50.0)
        with self.assertRaises(HomeError):
            bills_summary(validate({"bills": [
                {"name": "X", "amount": 1, "frequency": "daily"}]}), AS_OF)

class TestChores(unittest.TestCase):
    def test_rotation_balanced(self):
        s = chore_schedule(demo_data(), AS_OF, days=14)
        self.assertEqual(len(s["assignments"]), 21)
        self.assertEqual(s["assignments_per_person"],
                         {"Alex": 7, "Sam": 7, "Jordan": 7})
        dishes = [a for a in s["assignments"] if a["chore"] == "Dishes"]
        self.assertEqual([a["assigned_to"] for a in dishes[:4]],
                         ["Alex", "Sam", "Jordan", "Alex"])

    def test_no_people_unavailable(self):
        s = chore_schedule(validate({"chores": [
            {"name": "Dishes", "interval_days": 1}]}), AS_OF)
        self.assertFalse(s["schedule"]["available"])
        self.assertEqual(s["assignments"], [])

    def test_completion_log(self):
        c = completion_summary(demo_data())
        self.assertEqual((c["logged"], c["done"]), (6, 5))
        self.assertEqual(c["completion_rate_pct"], 83.3)
        self.assertEqual(c["per_person"]["Jordan"]["completion_rate_pct"],
                         50.0)
        empty = completion_summary(validate({}))
        self.assertFalse(empty["completion"]["available"])

class TestCli(unittest.TestCase):
    def test_validation_errors(self):
        with self.assertRaises(HomeError):
            validate({"inventory": [{"room": "kitchen"}]})
        with self.assertRaises(HomeError):
            validate({"bills": [{"name": "X", "due_day": 32}]})

    def test_cli_demo_and_errors(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["bills"]["monthly_total"], 355.0)
        code, _, err = run_cli(["summary", "/nonexistent.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_cli_subcommands_and_report(self):
        f = str(ROOT / "examples" / "synthetic_home.json")
        for cmd in ("summary", "inventory", "maintenance", "bills",
                    "warranties", "chores"):
            code, out, _ = run_cli([cmd, f])
            self.assertEqual(code, 0, cmd)
            json.loads(out)
        code, out, _ = run_cli(["report", f])
        self.assertEqual(code, 0)
        self.assertIn("SYNTHETIC", out)
        self.assertNotIn("SN-FRIDGE", out)
        self.assertIn("355", render_markdown(summarize(demo_data(), AS_OF)))

    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 3)
        out = json.loads(home_summary(
            str(ROOT / "examples" / "synthetic_home.json")))
        self.assertEqual(out["coverage"]["inventory_items"], 5)

if __name__ == "__main__":
    unittest.main()
