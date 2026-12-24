import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from travel.core import (plan_trip, budget_tracker, itinerary, PackingChecklist,
                         packing_state, convert_currency)
from travel.cli import demo, main
from travel.langchain_tools import TOOLS, SYSTEM_PROMPT

class TestTravel(unittest.TestCase):
    def test_plan_days_budget(self):
        p = plan_trip("T", "2027-03-10", "2027-03-14", ["A"], {"food": 500})
        self.assertEqual((p["days"], p["nights"], p["budget_per_day"]), (5, 4, 100.0))
    def test_plan_bad_dates(self):
        with self.assertRaises(ValueError):
            plan_trip("T", "2027-03-14", "2027-03-10", ["A"])
    def test_plan_no_budget_unavailable(self):
        p = plan_trip("T", "2027-03-10", "2027-03-10", ["A"])
        self.assertFalse(p["budget_total"]["available"])
    def test_budget_tracker(self):
        b = budget_tracker({"food": 400, "lodging": 600},
                           [{"category": "food", "amount": 450},
                            {"category": "lodging", "amount": 580}], days=5)
        self.assertEqual(b["remaining_total"], -30.0)
        self.assertEqual(b["over_budget_categories"], ["food"])
        self.assertEqual(b["spent_per_day"], 206.0)
    def test_budget_no_days_unavailable(self):
        b = budget_tracker({"food": 1}, [])
        self.assertFalse(b["spent_per_day"]["available"])
    def test_itinerary_overlap(self):
        r = itinerary([{"date": "2027-03-10", "start": "09:00", "end": "11:00", "title": "A"},
                       {"date": "2027-03-10", "start": "10:00", "end": "12:00", "title": "B"}])
        self.assertTrue(r["has_conflicts"]); self.assertEqual(r["conflicts"][0]["items"], ["A", "B"])
    def test_itinerary_clean_and_invalid(self):
        r = itinerary([{"date": "2027-03-10", "start": "09:00", "end": "10:00", "title": "A"},
                       {"date": "2027-03-11", "start": "10:00", "end": "09:00", "title": "Bad"}])
        self.assertEqual(r["day_count"], 2)
        self.assertEqual(r["conflicts"][0]["type"], "invalid_time_range")
    def test_packing(self):
        cl = PackingChecklist(["a", "b"]); cl.check("a")
        self.assertEqual(cl.state()["progress_pct"], 50.0)
        with self.assertRaises(ValueError): cl.check("zzz")
        self.assertEqual(packing_state(["a"], ["a"])["unpacked"], [])
    def test_currency_user_rate_only(self):
        self.assertFalse(convert_currency(100)["available"])
        self.assertEqual(convert_currency(100, 0.92, "USD", "EUR")["converted"], 92.0)
        with self.assertRaises(ValueError): convert_currency(100, 0)
    def test_demo_synthetic(self):
        d = demo(); self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["plan"]["budget_total"], 1450.0)
        self.assertTrue(d["itinerary"]["has_conflicts"])
    def test_cli_and_tools(self):
        self.assertEqual(main(["convert", "100", "--rate", "0.5"]), 0)
        self.assertEqual(len(TOOLS), 3); self.assertIn("No booking", SYSTEM_PROMPT)
        out = subprocess.run([sys.executable, "-m", "travel", "demo"],
            capture_output=True, text=True,
            cwd=Path(__file__).resolve().parent.parent)
        self.assertEqual(out.returncode, 0)
        self.assertTrue(json.loads(out.stdout)["demo"])

if __name__ == "__main__": unittest.main()
