import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from events.register import get_event, event_index, add_event
from events.budget import budget_summary, add_budget_item
from events.guests import rsvp_summary, add_guest, set_guest_status
from events.timeline import timeline, add_task
from events.runofshow import run_of_show, run_of_show_markdown, add_schedule_item
from events.cli import main

EVENT = {"name": "T", "date": "2026-03-20", "capacity": 10,
         "budget": [{"item": "Venue", "category": "venue", "planned": 2000,
                     "actual": 2100},
                    {"item": "Decor", "category": "decor", "planned": 300}],
         "guests": [{"name": "A", "status": "confirmed", "party_size": 2},
                    {"name": "B", "status": "checked_in", "party_size": 1},
                    {"name": "C", "status": "maybe", "party_size": 3},
                    {"name": "D", "status": "declined"}],
         "tasks": [{"title": "Pay deposit", "due": "2026-02-20",
                    "status": "todo", "vendor": "V"},
                   {"title": "Book", "due": "2026-02-01", "status": "done"},
                   {"title": "Badges", "due": "2026-03-01",
                    "status": "in_progress"}],
         "schedule": [{"time": "18:30", "title": "Dinner", "duration_min": 60},
                      {"time": "17:00", "title": "Doors", "duration_min": 30},
                      {"time": "17:45", "title": "Talk", "duration_min": 30}]}


class TestRegister(unittest.TestCase):
    def test_get_event_and_index(self):
        data = {"events": [EVENT, {"name": "U", "date": "2026-04-01"}]}
        self.assertEqual(get_event(data, "U")["name"], "U")
        with self.assertRaises(ValueError):
            get_event(data)  # ambiguous
        with self.assertRaises(ValueError):
            get_event(data, "nope")
        self.assertEqual(event_index(data)["event_count"], 2)

    def test_add_event_validation(self):
        data = {"events": []}
        add_event(data, "Party", "2026-05-01", capacity=20)
        with self.assertRaises(ValueError):
            add_event(data, "Party", "2026-05-02")
        with self.assertRaises(ValueError):
            add_event(data, "X", "2026-05-02", capacity=0)


class TestBudget(unittest.TestCase):
    def test_planned_vs_actual(self):
        out = budget_summary(EVENT)
        self.assertEqual(out["planned_total"], 2300)
        self.assertEqual(out["actual_total_recorded"], 2100)
        self.assertEqual(out["variance_on_recorded"], 100)
        self.assertEqual(out["over_budget_items"], ["Venue"])
        self.assertEqual(out["items_with_actual"], 1)
        decor = [i for i in out["items"] if i["item"] == "Decor"][0]
        self.assertIsNone(decor["variance"])  # unavailable, not zero

    def test_missing_budget_unavailable(self):
        self.assertFalse(budget_summary({"name": "X"})["available"])

    def test_add_budget_item_validation(self):
        ev = {}
        add_budget_item(ev, "Food", 100, actual=90)
        self.assertEqual(ev["budget"][0]["actual"], 90)
        with self.assertRaises(ValueError):
            add_budget_item(ev, "Food", -5)


class TestGuests(unittest.TestCase):
    def test_rsvp_counts_and_capacity(self):
        out = rsvp_summary(EVENT)
        self.assertEqual(out["confirmed_headcount"], 3)  # 2 confirmed + 1 in
        self.assertEqual(out["maybe_headcount"], 3)
        self.assertEqual(out["status_counts"]["declined"], 1)
        self.assertEqual(out["capacity"]["seats_remaining"], 7)
        self.assertFalse(out["capacity"]["over_capacity"])
        self.assertFalse(out["capacity"]["at_risk_if_maybes_confirm"])

    def test_over_capacity_flag(self):
        ev = {"name": "X", "capacity": 2,
              "guests": [{"name": "A", "status": "confirmed", "party_size": 3}]}
        self.assertTrue(rsvp_summary(ev)["capacity"]["over_capacity"])

    def test_no_capacity_unavailable(self):
        out = rsvp_summary({"name": "X", "guests": []})
        self.assertFalse(out["capacity"]["available"])

    def test_add_and_set_guest(self):
        ev = {}
        add_guest(ev, "A", status="invited", party_size=2)
        set_guest_status(ev, "A", "confirmed")
        self.assertEqual(ev["guests"][0]["status"], "confirmed")
        with self.assertRaises(ValueError):
            add_guest(ev, "A")
        with self.assertRaises(ValueError):
            add_guest(ev, "B", status="coming")
        with self.assertRaises(ValueError):
            set_guest_status(ev, "ZZZ", "confirmed")


class TestTimeline(unittest.TestCase):
    def test_overdue_vs_fixed_today(self):
        out = timeline(EVENT, today="2026-03-01")
        self.assertEqual(out["overdue_count"], 1)
        self.assertEqual(out["overdue"][0]["title"], "Pay deposit")
        self.assertEqual(out["due_today"], ["Badges"])
        self.assertEqual(out["vendors"], ["V"])
        self.assertEqual(out["tasks"][0]["title"], "Book")  # sorted by due

    def test_done_task_never_overdue_and_bad_date(self):
        ev = {"name": "X", "tasks": [
            {"title": "Old done", "due": "2020-01-01", "status": "done"},
            {"title": "Broken", "due": "next Friday", "status": "todo"}]}
        out = timeline(ev, today="2026-03-01")
        self.assertEqual(out["overdue_count"], 0)
        self.assertEqual(len(out["date_errors"]), 1)
        with self.assertRaises(ValueError):
            add_task({}, "T", "03/01/2026")


class TestRunOfShow(unittest.TestCase):
    def test_order_gap_overlap(self):
        out = run_of_show(EVENT)
        self.assertEqual([i["title"] for i in out["items"]],
                         ["Doors", "Talk", "Dinner"])
        self.assertEqual(out["items"][0]["end_time"], "17:30")
        kinds = {(f["type"], f["item"]) for f in out["flags"]}
        self.assertIn(("gap", "Doors"), kinds)       # 17:30 -> 17:45
        self.assertIn(("gap", "Talk"), kinds)        # 18:15 -> 18:30
        ev = {"name": "X", "schedule": [
            {"time": "17:00", "title": "A", "duration_min": 60},
            {"time": "17:30", "title": "B", "duration_min": 30},
            {"time": "18:00", "title": "C"},
            {"time": "18:30", "title": "D", "duration_min": 15}]}
        out2 = run_of_show(ev)
        self.assertEqual(out2["flags"][0]["type"], "overlap")
        self.assertEqual(out2["flags"][0]["overlap_min"], 30)
        self.assertEqual(out2["flags"][1]["type"], "unknown_duration")
        self.assertIsNone(out2["items"][2]["end_time"])

    def test_markdown_export(self):
        md = run_of_show_markdown(EVENT)
        self.assertIn("# Run of show — T", md)
        self.assertIn("| 17:00 | 17:30 | Doors |", md)
        with self.assertRaises(ValueError):
            add_schedule_item({}, "5pm", "Doors")


class TestCliAndDemo(unittest.TestCase):
    def test_demo(self):
        self.assertEqual(main(["demo"]), 0)

    def test_cli_roundtrip_and_errors(self):
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "events.json"
            reg.write_text(json.dumps({"events": []}))
            self.assertEqual(main(["add-event", str(reg), "--name", "Party",
                                   "--date", "2026-05-01",
                                   "--capacity", "20"]), 0)
            self.assertEqual(main(["add-guest", str(reg), "--name", "A",
                                   "--status", "confirmed",
                                   "--party-size", "2"]), 0)
            self.assertEqual(main(["set-rsvp", str(reg), "--name", "A",
                                   "--status", "checked_in"]), 0)
            self.assertEqual(main(["add-budget", str(reg), "--item", "Food",
                                   "--planned", "100"]), 0)
            self.assertEqual(main(["add-task", str(reg), "--title", "Book",
                                   "--due", "2026-04-01"]), 0)
            self.assertEqual(main(["add-schedule", str(reg), "--time", "17:00",
                                   "--title", "Doors",
                                   "--duration-min", "30"]), 0)
            for cmd in ("list", "budget", "rsvp", "summary"):
                self.assertEqual(main([cmd, str(reg)]), 0, cmd)
            self.assertEqual(main(["timeline", str(reg),
                                   "--today", "2026-03-01"]), 0)
            self.assertEqual(main(["run-of-show", str(reg),
                                   "--format", "markdown"]), 0)
            self.assertEqual(main(["budget", str(Path(d) / "missing.json")]), 2)
            self.assertEqual(main(["add-guest", str(reg), "--name", "B",
                                   "--status", "coming"]), 2)

    def test_langchain_tools_plain(self):
        from events import langchain_tools as lt
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "events.json"
            reg.write_text(json.dumps({"events": [EVENT]}))
            self.assertEqual(json.loads(lt.list_events(str(reg)))["event_count"], 1)
            self.assertEqual(json.loads(lt.event_budget(str(reg)))["planned_total"], 2300)
            self.assertEqual(json.loads(lt.event_rsvp(str(reg)))["confirmed_headcount"], 3)
            self.assertEqual(json.loads(
                lt.event_timeline(str(reg), today="2026-03-01"))["overdue_count"], 1)
            self.assertIn("Run of show", lt.event_run_of_show(str(reg), fmt="markdown"))


if __name__ == "__main__":
    unittest.main()
