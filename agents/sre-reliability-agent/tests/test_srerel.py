import io, json, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from srerel.cli import main
from srerel.ingest import load_json
from srerel.slo import slo_report
from srerel.toil import toil_analysis
from srerel.backlog import prioritize_backlog

ROOT = Path(__file__).resolve().parent.parent

def write(tmp, name, obj):
    p = Path(tmp) / name; p.write_text(json.dumps(obj)); return str(p)

class TestSreRel(unittest.TestCase):
    def setUp(self):
        self.slo = {s["name"]: s for s in
                    slo_report(load_json(ROOT / "examples/synthetic_slo.json"))["services"]}
    def test_slo_exhausted_budget_math(self):
        s = self.slo["synthetic-checkout-api"]
        self.assertEqual(s["observed_pct"], 99.85)
        self.assertEqual(s["bad_events_allowed"], 10000.0)
        self.assertEqual(s["error_budget_remaining_events"], -5000.0)
        self.assertEqual(s["error_budget_remaining_pct"], -50.0)
        self.assertEqual(s["burn_rate"], 1.5)
        self.assertEqual(s["status"], "error_budget_exhausted")
        self.assertEqual(s["allowed_downtime_minutes_in_window"], 43.2)
    def test_slo_within_budget(self):
        s = self.slo["synthetic-search-api"]
        self.assertEqual(s["error_budget_remaining_pct"], 40.0)
        self.assertEqual(s["burn_rate"], 0.6)
        self.assertEqual(s["status"], "within_budget")
    def test_slo_pct_plus_elapsed_budget(self):
        s = self.slo["synthetic-notifications"]
        self.assertEqual(s["burn_rate"], 0.8)
        self.assertEqual(s["error_budget_remaining_pct"], 60.0)
        self.assertFalse(s["error_budget_remaining_events"]["available"])
    def test_slo_missing_observed_unavailable(self):
        s = self.slo["synthetic-legacy-reports"]
        self.assertEqual(s["status"], "unavailable")
    def test_slo_invalid_counts_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            r = slo_report(load_json(write(t, "s.json", {"services": [
                {"name": "x", "target_pct": 99.9, "total_events": 10,
                 "good_events": 11}]})))
            self.assertEqual(r["services"][0]["status"], "unavailable")
    def test_slo_burn_only_without_elapsed(self):
        with tempfile.TemporaryDirectory() as t:
            r = slo_report(load_json(write(t, "s.json", {"services": [
                {"name": "x", "target_pct": 99.0, "observed_pct": 98.0}]})))
            s = r["services"][0]
            self.assertEqual(s["burn_rate"], 2.0)
            self.assertFalse(s["error_budget_remaining_pct"]["available"])
            self.assertEqual(s["status"], "burning_faster_than_budget")
    def test_toil_totals_and_automatable(self):
        r = toil_analysis(load_json(ROOT / "examples/synthetic_toil.json"))
        self.assertEqual(r["total_toil_hours_per_week"], 15.5)
        self.assertEqual(r["automatable_hours_per_week"], 13.5)
        self.assertEqual(r["toil_share_of_capacity_pct"], 9.69)
        self.assertEqual(r["top_task"], "Synthetic manual deploys")
        self.assertEqual(len(r["incomplete_entries"]), 1)
    def test_toil_occurrences_times_minutes(self):
        r = toil_analysis(load_json(ROOT / "examples/synthetic_toil.json"))
        triage = [e for e in r["entries_ranked_by_hours"]
                  if "alert triage" in e["task"]][0]
        self.assertEqual(triage["hours_per_week"], 4.5)
    def test_toil_no_capacity_share_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            r = toil_analysis(load_json(write(t, "t.json", {"entries": [
                {"task": "a", "hours_per_week": 2}]})))
            self.assertFalse(r["toil_share_of_capacity_pct"]["available"])
    def test_backlog_ranking_and_quadrants(self):
        r = prioritize_backlog(load_json(ROOT / "examples/synthetic_backlog.json"))
        self.assertEqual([e["title"] for e in r["ranked"]], [
            "Synthetic alert threshold tuning",
            "Synthetic automate certificate rotation",
            "Synthetic multi-region failover",
            "Synthetic dashboard cleanup"])
        self.assertEqual(r["ranked"][1]["priority_score"], 2.0)
        self.assertEqual(r["ranked"][1]["quadrant"], "quick_win")
        self.assertEqual(len(r["unranked_incomplete"]), 1)
    def test_backlog_out_of_scale_unranked(self):
        with tempfile.TemporaryDirectory() as t:
            r = prioritize_backlog(load_json(write(t, "b.json", {"items": [
                {"title": "x", "impact": 9, "effort": 1}]})))
            self.assertEqual(r["ranked"], [])
            self.assertEqual(len(r["unranked_incomplete"]), 1)
    def test_cli_demo_exit0_and_synthetic_label(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["demo"]), 0)
        out = json.loads(buf.getvalue())
        self.assertIn("SYNTHETIC", out["data_label"])
        self.assertEqual(out["slo"]["summary"]["exhausted"],
                         ["synthetic-checkout-api"])
    def test_cli_missing_file_exit2(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["slo", "/nonexistent/x.json"]), 2)

if __name__ == "__main__":
    unittest.main()
