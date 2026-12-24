import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wellness.cli import main
from wellness.store import (add_entry, goal_progress, load_entries,
                            streaks, trends)
ROOT = Path(__file__).resolve().parent.parent
LOADED = load_entries(ROOT/"examples"/"synthetic_log.json")
E = LOADED["entries"]
def run_cli(args):
    buf = io.StringIO()
    with redirect_stdout(buf): code = main(args)
    return code, buf.getvalue()

class TestTrends(unittest.TestCase):
    def test_synthetic_label_and_averages(self):
        self.assertTrue(LOADED["synthetic_sample"])
        t = trends(E)  # as_of = 2026-01-14
        w7 = t["windows"]["7d"]
        self.assertEqual(w7["days_logged"], 7)
        # sleep Jan8-14: 7.5,8,7,7.5,6.5,8,7.5 = 52/7
        self.assertEqual(w7["metrics"]["sleep_hours"]["average"], 7.43)
        w30 = t["windows"]["30d"]
        self.assertEqual(w30["metrics"]["workout_minutes"]["total"], 415.0)
        self.assertEqual(w30["habits"]["meditation"]["done_days"], 12)
    def test_missing_metric_unavailable_not_zero(self):
        rows = [{"date":"2026-01-01","sleep_hours":None,"workout_minutes":30.0,
                 "steps":None,"habits":{}}]
        t = trends(rows)
        self.assertFalse(t["windows"]["7d"]["metrics"]["sleep_hours"]["available"])
        self.assertEqual(t["windows"]["7d"]["metrics"]["workout_minutes"]["average"], 30.0)
    def test_streaks(self):
        s = streaks(E, "meditation")  # missed Jan 4 and Jan 10
        self.assertEqual(s["current_streak_days"], 4)   # Jan 11-14
        self.assertEqual(s["longest_streak_days"], 5)   # Jan 5-9
        self.assertEqual(s["total_done_days"], 12)
        self.assertFalse(streaks(E, "yoga")["available"])
    def test_goal_progress(self):
        g = goal_progress(E, "workout_minutes", 600, window_days=30)
        self.assertEqual(g["current"], 415.0)
        self.assertEqual(g["progress_pct"], 69.2)
        g2 = goal_progress(E, "sleep_hours", 7.5, mode="average")
        self.assertAlmostEqual(g2["current"], 7.29, places=2)  # 102/14
        rows = [{"date":"2026-01-01","sleep_hours":None,"workout_minutes":None,
                 "steps":None,"habits":{}}]
        self.assertFalse(goal_progress(rows, "steps", 10000)["available"])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError): goal_progress(E, "bogus", 10)
        with self.assertRaises(ValueError): goal_progress(E, "steps", 0)
        with self.assertRaises(ValueError): trends([])

class TestStoreAndCli(unittest.TestCase):
    def test_log_roundtrip_replace_by_date(self):
        with tempfile.TemporaryDirectory() as t:
            p = str(Path(t)/"log.json")
            add_entry(p, {"date":"2026-02-01","sleep_hours":7,"habits":{"x":True}})
            add_entry(p, {"date":"2026-02-01","sleep_hours":8,"habits":{"x":True}})
            loaded = load_entries(p)
            self.assertEqual(len(loaded["entries"]), 1)
            self.assertEqual(loaded["entries"][0]["sleep_hours"], 8.0)
    def test_cli_demo_and_log(self):
        code, out = run_cli(["demo"]); self.assertEqual(code, 0)
        d = json.loads(out); self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["meditation_streak"]["current_streak_days"], 4)
        with tempfile.TemporaryDirectory() as t:
            p = str(Path(t)/"log.json")
            code, out = run_cli(["log",p,"--date","2026-02-01","--sleep","7.5",
                                 "--habit","meditation=done"])
            self.assertEqual(code, 0)
            code, out = run_cli(["trends",p])
            self.assertEqual(json.loads(out)["windows"]["7d"]
                             ["metrics"]["sleep_hours"]["average"], 7.5)
    def test_cli_error_exit_2(self):
        err = io.StringIO()
        with redirect_stderr(err): code = main(["trends","/nope.json"])
        self.assertEqual(code, 2)
    def test_langchain_tools_and_no_medical_advice(self):
        from wellness import langchain_tools as lt
        fn = lt.habit_streak
        path = str(ROOT/"examples"/"synthetic_log.json")
        out = fn.invoke({"path":path,"habit":"meditation"}) if hasattr(fn,"invoke") else fn(path,"meditation")
        self.assertEqual(json.loads(out)["longest_streak_days"], 5)
        self.assertIn("NO medical advice", lt.SYSTEM_PROMPT)
if __name__ == "__main__": unittest.main()
