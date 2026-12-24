import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from productmgr.cli import main
from productmgr.core import (ProductError, add_experiment, add_roadmap_item,
                             add_story, empty_store, experiment_view,
                             load_store, metrics_tree, rank_roadmap,
                             release_notes, rice_score, set_metric, story_text)
from productmgr.langchain_tools import TOOLS, rice_ranking
from productmgr.report import build_report, render_markdown

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "synthetic_product.json"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestRice(unittest.TestCase):
    def test_rice_math_and_ranking(self):
        s = empty_store()
        add_roadmap_item(s, "A", "2027-Q1", reach=2000, impact=2,
                         confidence=0.8, effort=4)   # 800
        add_roadmap_item(s, "B", "2027-Q1", reach=500, impact=1,
                         confidence=0.9, effort=2)   # 225
        r = rank_roadmap(s)
        self.assertEqual([x["title"] for x in r["ranked"]], ["A", "B"])
        self.assertEqual(r["ranked"][0]["value"], 800.0)
        self.assertEqual(r["ranked"][1]["rank"], 2)

    def test_missing_rice_input_unavailable_never_invented(self):
        s = empty_store()
        item = add_roadmap_item(s, "No reach", "2027-Q2", impact=1,
                                confidence=0.5, effort=6)
        score = rice_score(item)
        self.assertFalse(score["available"])
        self.assertIsNone(score["value"])
        self.assertIn("reach", score["reason"])
        self.assertEqual(len(rank_roadmap(s)["unscored"]), 1)

    def test_validation(self):
        s = empty_store()
        with self.assertRaises(ProductError):
            add_roadmap_item(s, "X", "Q1-2027")
        with self.assertRaises(ProductError):
            add_roadmap_item(s, "X", "2027-Q1", confidence=80)  # must be 0..1
        with self.assertRaises(ProductError):
            add_roadmap_item(s, "X", "2027-Q1", effort=0)
        with self.assertRaises(ProductError):
            add_roadmap_item(s, "X", "2027-Q1", status="doing")


class TestStoriesAndReleaseNotes(unittest.TestCase):
    def test_story_format_and_backlog(self):
        s = empty_store()
        add_roadmap_item(s, "Feat", "2027-Q1")
        st = add_story(s, "admin", "to export rows", "I save time",
                       acceptance_criteria=["CSV has header"], points=3,
                       roadmap_id="RM-1")
        self.assertEqual(story_text(st),
                         "As a admin, I want to export rows, so that I save time.")
        with self.assertRaises(ProductError):
            add_story(s, "a", "b", "c", roadmap_id="RM-99")

    def test_release_notes_grouped_by_type_completed_only(self):
        s = load_store(SAMPLE)
        rn = release_notes(s, version="v1.2", date="2026-12-24")
        # shipped RM-3/RM-5/RM-6 + done US-3 = 4
        self.assertEqual(rn["completed_items"], 4)
        self.assertEqual(set(rn["groups"]), {"fix", "improvement", "chore"})
        self.assertEqual(len(rn["groups"]["fix"]), 2)  # RM-3 + US-3
        self.assertIn("## Fixes", rn["markdown"])
        self.assertNotIn("Onboarding checklist", rn["markdown"])  # not shipped

    def test_release_notes_empty_store_honest(self):
        rn = release_notes(empty_store())
        self.assertEqual(rn["completed_items"], 0)
        self.assertIn("nothing to announce", rn["markdown"])


class TestMetricsExperiments(unittest.TestCase):
    def test_metrics_tree_progress_and_missing(self):
        s = load_store(SAMPLE)
        m = metrics_tree(s)
        self.assertEqual(m["north_star"]["progress_pct"], 70.0)  # 420/600
        self.assertEqual(m["north_star"]["gap"], 180)
        retention = [x for x in m["input_metrics"]
                     if x["name"] == "week-4 retention"][0]
        self.assertFalse(retention["available"])
        self.assertIsNone(retention["progress_pct"])

    def test_no_north_star_unavailable(self):
        m = metrics_tree(empty_store())
        self.assertFalse(m["north_star"]["available"])

    def test_experiment_lift_and_pending(self):
        s = load_store(SAMPLE)
        views = {e["id"]: experiment_view(e) for e in s["experiments"]}
        self.assertEqual(views["EXP-1"]["lift_pct"], 20.0)   # 20 -> 24
        self.assertEqual(views["EXP-3"]["lift_pct"], -10.0)  # 10 -> 9
        self.assertFalse(views["EXP-2"]["available"])
        self.assertIsNone(views["EXP-2"]["lift_pct"])

    def test_set_metric_and_add_experiment_validation(self):
        s = empty_store()
        set_metric(s, "actives", current=10, target=20, north_star=True)
        self.assertEqual(metrics_tree(s)["north_star"]["progress_pct"], 50.0)
        with self.assertRaises(ProductError):
            add_experiment(s, "E", "h", "m", decision="maybe")


class TestCliAndReport(unittest.TestCase):
    def test_demo_synthetic_numbers(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertIn("SYNTHETIC", d["data_label"])
        top = d["rice_ranking"]["ranked"][0]
        self.assertEqual((top["id"], top["value"]), ("RM-3", 2000.0))
        self.assertEqual(d["backlog"]["unestimated_stories"], 1)

    def test_add_list_score_report_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            store = str(Path(t) / "store.json")
            code, out, _ = run_cli(["add", "roadmap", "--store", store,
                                    "--title", "Thing", "--quarter", "2027-Q1",
                                    "--reach", "100", "--impact", "1",
                                    "--confidence", "0.5", "--effort", "1"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["added"]["id"], "RM-1")
            code, out, _ = run_cli(["score", "--store", store])
            self.assertEqual(json.loads(out)["ranked"][0]["value"], 50.0)
            code, out, _ = run_cli(["add", "story", "--store", store,
                                    "--persona", "user", "--need", "x",
                                    "--benefit", "y", "--acceptance", "works"])
            self.assertEqual(code, 0)
            code, out, _ = run_cli(["list", "--store", store])
            self.assertEqual(len(json.loads(out)["stories"]), 1)
            code, out, _ = run_cli(["report", "--store", store])
            self.assertEqual(code, 0)
            self.assertIn("# Product report", out)

    def test_cli_errors_exit_2(self):
        code, _, err = run_cli(["list", "--store", "/nonexistent/x.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        with tempfile.TemporaryDirectory() as t:
            store = str(Path(t) / "s.json")
            code, _, err = run_cli(["add", "roadmap", "--store", store,
                                    "--title", "X", "--quarter", "bogus"])
            self.assertEqual(code, 2)

    def test_markdown_report_and_langchain_tools(self):
        md = render_markdown(build_report(load_store(SAMPLE)))
        self.assertIn("SYNTHETIC", md)
        self.assertIn("Unscored: Mobile push notifications", md)
        self.assertEqual(len(TOOLS), 4)
        ranking = json.loads(rice_ranking(str(SAMPLE))
                             if not hasattr(rice_ranking, "invoke")
                             else rice_ranking.invoke({"store_path": str(SAMPLE)}))
        self.assertEqual(ranking["ranked"][0]["id"], "RM-3")


if __name__ == "__main__":
    unittest.main()
