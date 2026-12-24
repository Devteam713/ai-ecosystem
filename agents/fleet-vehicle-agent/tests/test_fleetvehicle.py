import io, json, sys, unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fleetvehicle.cli import main
from fleetvehicle.costs import cost_of_ownership, repair_history
from fleetvehicle.fuel import fuel_summary
from fleetvehicle.ingest import FleetError, load_fleet, mask, validate
from fleetvehicle.langchain_tools import TOOLS, fleet_summary
from fleetvehicle.maintenance import maintenance_schedule
from fleetvehicle.register import renewal_alerts, vehicle_register
from fleetvehicle.report import render_markdown, summarize

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)

def demo_data():
    return load_fleet(ROOT / "examples" / "synthetic_fleet.json")

def run_cli(args):
    buf, err = io.StringIO(), io.StringIO()
    with redirect_stdout(buf), redirect_stderr(err):
        code = main(args)
    return code, buf.getvalue(), err.getvalue()

class TestRegister(unittest.TestCase):
    def test_masking(self):
        self.assertEqual(mask("1EXAMPLE0000001234"), "**************1234")
        self.assertEqual(mask("SYN-1234", keep=2), "******34")
        reg = vehicle_register(demo_data(), AS_OF)
        blob = json.dumps(reg)
        self.assertNotIn("1EXAMPLE", blob)
        self.assertNotIn("POL-987654321", blob)
        self.assertNotIn("SYN-1234", blob)

    def test_renewal_statuses(self):
        alerts = renewal_alerts(demo_data(), AS_OF, window_days=30)
        got = {(a["vehicle_id"], a["kind"]): a["status"]
               for a in alerts["alerts"]}
        self.assertEqual(got, {("truck-1", "registration"): "overdue",
                               ("truck-1", "insurance"): "due_soon"})
        reg = vehicle_register(demo_data(), AS_OF)
        car = reg["vehicles"][1]
        self.assertEqual(car["insurance"]["status"], "ok")
        self.assertFalse(car["registration"]["available"])

class TestMaintenance(unittest.TestCase):
    def test_date_and_mileage(self):
        m = maintenance_schedule(demo_data(), AS_OF)
        by = {(t["vehicle_id"], t["task"]): t for t in m["tasks"]}
        oil = by[("truck-1", "Oil change")]
        self.assertEqual(oil["next_due_mileage"], 84500)
        self.assertEqual(oil["miles_remaining"], 300)
        self.assertEqual(oil["status"], "due_soon")  # mileage triggers
        self.assertGreater(oil["days_remaining"], 30)
        tires = by[("truck-1", "Tire rotation")]
        self.assertEqual(tires["status"], "overdue")  # date triggers
        self.assertEqual(tires["days_remaining"], -4)
        self.assertEqual(by[("truck-1", "Brake inspection")]["status"], "ok")
        mystery = by[("car-2", "Mystery check (no schedule supplied)")]
        self.assertFalse(mystery["status"]["available"])
        self.assertEqual(m["counts"],
                         {"overdue": 1, "due_soon": 1, "ok": 2,
                          "unavailable": 1})

    def test_alerts_only_and_vehicle_filter(self):
        m = maintenance_schedule(demo_data(), AS_OF, vehicle_id="truck-1",
                                 alerts_only=True)
        self.assertEqual([t["task"] for t in m["tasks"]],
                         ["Tire rotation", "Oil change"])
        with self.assertRaises(FleetError):
            maintenance_schedule(demo_data(), AS_OF, vehicle_id="nope")

class TestFuel(unittest.TestCase):
    def test_mpg_full_to_full_and_cost_per_mile(self):
        f = fuel_summary(demo_data())["vehicles"]
        truck = f["truck-1"]
        self.assertEqual(truck["mpg"]["value"], 30.0)  # 1200 mi / 40 gal
        self.assertEqual(len(truck["mpg"]["segments"]), 2)
        self.assertEqual(truck["total_fuel_cost"], 165.0)
        self.assertEqual(truck["fuel_cost_per_mile"]["value"], 0.1)
        car = f["car-2"]
        self.assertFalse(car["mpg"]["available"])  # only one full fill
        self.assertEqual(car["fuel_cost_per_mile"]["value"], 0.08)

    def test_missing_cost_unavailable(self):
        data = validate({"vehicles": [{"id": "v1"}],
                         "fuel_log": [
                             {"vehicle_id": "v1", "odometer": 100,
                              "gallons": 5, "full_tank": True},
                             {"vehicle_id": "v1", "odometer": 300,
                              "gallons": 5, "full_tank": True}]})
        f = fuel_summary(data)["vehicles"]["v1"]
        self.assertEqual(f["mpg"]["value"], 40.0)
        self.assertFalse(f["total_fuel_cost"]["available"])
        self.assertFalse(f["fuel_cost_per_mile"]["available"])

class TestCosts(unittest.TestCase):
    def test_tco_complete_and_incomplete(self):
        tco = cost_of_ownership(demo_data())["vehicles"]
        truck = tco["truck-1"]
        self.assertEqual(truck["total_cost_of_ownership"], 30520.0)
        self.assertEqual(truck["miles_owned"], 24200)
        self.assertAlmostEqual(truck["tco_cost_per_mile"]["value"],
                               1.2612, places=4)
        car = tco["car-2"]
        self.assertFalse(car["total_cost_of_ownership"]["available"])
        self.assertIn("purchase_price",
                      car["total_cost_of_ownership"]["reason"])
        self.assertEqual(car["known_subtotal"], 242.0)

    def test_repair_history(self):
        r = repair_history(demo_data())["vehicles"]["truck-1"]
        self.assertEqual(r["repair_count"], 2)
        self.assertEqual(r["total_repair_cost"], 1070.0)
        self.assertEqual(r["repairs"][0]["description"],
                         "Brake pads and rotors")

class TestIngestAndCli(unittest.TestCase):
    def test_validation_errors(self):
        with self.assertRaises(FleetError):
            validate({"vehicles": []})
        with self.assertRaises(FleetError):
            validate({"vehicles": [{"id": "a"}, {"id": "a"}]})
        with self.assertRaises(FleetError):
            validate({"vehicles": [{"id": "a", "current_mileage": -5}]})

    def test_unknown_vehicle_rows_warned_and_excluded(self):
        data = validate({"vehicles": [{"id": "a"}],
                         "repairs": [{"vehicle_id": "ghost", "cost": 10}]})
        self.assertEqual(len(data["_warnings"]), 1)
        self.assertEqual(repair_history(data)["vehicles"]["a"]
                         ["repair_count"], 0)

    def test_cli_demo_and_errors(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["maintenance"]["counts"]["overdue"], 1)
        code, _, err = run_cli(["summary", "/nonexistent.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_cli_subcommands_and_report(self):
        f = str(ROOT / "examples" / "synthetic_fleet.json")
        for cmd in ("summary", "vehicles", "maintenance", "fuel",
                    "renewals", "repairs", "costs"):
            code, out, _ = run_cli([cmd, f])
            self.assertEqual(code, 0, cmd)
            json.loads(out)
        code, out, _ = run_cli(["report", f])
        self.assertEqual(code, 0)
        self.assertIn("SYNTHETIC", out)
        self.assertNotIn("1EXAMPLE", out)
        md = render_markdown(summarize(demo_data(), AS_OF))
        self.assertIn("30520", md)

    def test_langchain_tools_plain(self):
        self.assertEqual(len(TOOLS), 3)
        out = json.loads(fleet_summary(
            str(ROOT / "examples" / "synthetic_fleet.json")))
        self.assertEqual(out["coverage"]["vehicles"], 2)

if __name__ == "__main__":
    unittest.main()
