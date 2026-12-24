import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ceostrategy.brief import build_brief, render_markdown
from ceostrategy.cli import main
from ceostrategy.decisions import decision_report, score_decision, swot_report
from ceostrategy.okrs import kr_progress, okr_report
from ceostrategy.portfolio import portfolio_report
from ceostrategy.scenarios import run_scenario, scenario_report
from ceostrategy.store import StoreError, empty_store, load_store

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "synthetic_strategy.json"


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestOkrs(unittest.TestCase):
    def test_higher_and_lower_progress_math(self):
        self.assertEqual(kr_progress(
            {"current": 180, "target": 300, "baseline": 100}
        )["progress_pct"], 40.0)
        self.assertEqual(kr_progress(
            {"current": 6.5, "target": 4.0, "baseline": 8.0,
             "direction": "lower"})["progress_pct"], 37.5)

    def test_missing_inputs_unavailable_never_invented(self):
        kr = kr_progress({"current": None, "target": 10})
        self.assertFalse(kr["available"])
        self.assertIsNone(kr["progress_pct"])
        self.assertIn("current", kr["reason"])
        kr = kr_progress({"current": 5, "target": 2, "direction": "lower"})
        self.assertFalse(kr["available"])
        self.assertIn("baseline", kr["reason"])

    def test_at_risk_and_incomplete_flags_on_example(self):
        report = okr_report(load_store(EXAMPLE))
        by_id = {o["id"]: o for o in report["objectives"]}
        self.assertEqual(by_id["O1"]["progress_pct"], 51.0)
        self.assertEqual(by_id["O1"]["status"], "on_track")
        self.assertEqual(by_id["O2"]["status"], "at_risk")
        self.assertEqual(by_id["O3"]["status"], "incomplete_data")
        self.assertEqual(report["mean_progress_pct"], 37.83)
        self.assertEqual(report["at_risk_or_overdue"], ["O2"])

    def test_overdue_and_empty_store(self):
        store = {"meta": {"as_of": "2026-04-15"}, "okrs": [{
            "id": "O1", "start_date": "2026-01-01",
            "due_date": "2026-03-31",
            "key_results": [{"id": "K1", "current": 1, "target": 2}]}]}
        self.assertEqual(okr_report(store)["objectives"][0]["status"],
                         "overdue")
        self.assertFalse(okr_report(empty_store())["available"])


class TestDecisionsAndSwot(unittest.TestCase):
    def test_weighted_scoring_hand_checked(self):
        d = score_decision({
            "id": "D1",
            "criteria": [{"name": "impact", "weight": 3},
                         {"name": "cost_efficiency", "weight": 2},
                         {"name": "risk_safety", "weight": 1}],
            "options": [
                {"name": "direct", "scores": {"impact": 9,
                 "cost_efficiency": 6, "risk_safety": 7}},
                {"name": "partner", "scores": {"impact": 7,
                 "cost_efficiency": 9, "risk_safety": 8}},
                {"name": "acquire", "scores": {"impact": 8,
                 "cost_efficiency": 4}}]})
        scores = {o["name"]: o["weighted_score"] for o in d["options"]}
        self.assertEqual(scores["direct"], 7.6667)
        self.assertEqual(scores["partner"], 7.8333)
        self.assertIsNone(scores["acquire"])  # missing score, not zero
        self.assertEqual(d["scoring_winner"], "partner")
        self.assertEqual(d["winner_margin"], 0.1666)

    def test_swot_means_cover_rated_items_only(self):
        report = swot_report(load_store(EXAMPLE))
        self.assertEqual(report["total_items"], 6)
        self.assertEqual(report["quadrants"]["strengths"]["mean_impact"],
                         3.5)
        self.assertEqual(report["quadrants"]["threats"]["mean_impact"], 4.0)
        self.assertFalse(swot_report(empty_store())["available"])
        self.assertFalse(decision_report(empty_store())["available"])


class TestPortfolio(unittest.TestCase):
    def test_ranking_budget_and_unranked(self):
        report = portfolio_report(load_store(EXAMPLE), budget_usd=40000)
        self.assertEqual([i["id"] for i in report["ranking"]],
                         ["I1", "I3", "I5", "I2"])
        self.assertEqual(report["ranking"][0]["priority_score"], 4.5)
        self.assertEqual(report["ranking"][1]["impact_per_10k_usd"], 12.0)
        self.assertEqual(report["unranked"],
                         [{"id": "I4", "reason": "missing cost_usd"}])
        fit = report["budget_fit"]
        self.assertEqual(fit["selected_ids"], ["I1", "I3", "I5"])
        self.assertEqual(fit["selected_cost_usd"], 40000.0)
        self.assertEqual(fit["selected_impact_total"], 22.0)
        self.assertEqual(report["total_cost_usd_known"], 90000.0)

    def test_confidence_adjustment_and_missing_confidence(self):
        report = portfolio_report(load_store(EXAMPLE))
        by_id = {i["id"]: i for i in report["ranking"]}
        self.assertEqual(by_id["I1"]["adjusted_priority_score"], 3.6)
        self.assertIsNone(by_id["I5"]["adjusted_priority_score"])
        self.assertIn("confidence", by_id["I5"]["adjusted_reason"])


class TestScenarios(unittest.TestCase):
    def test_compounding_margin_and_weighted_final(self):
        report = scenario_report(load_store(EXAMPLE))
        s = report["scenarios"][0]
        self.assertEqual(s["cases"]["base"]["final_value"], 121550.62)
        self.assertEqual(s["cases"]["bull"]["final_value"], 157351.94)
        self.assertEqual(s["cases"]["bear"]["final_value"], 92236.82)
        self.assertEqual(s["cases"]["base"]["final_profit"], 24310.12)
        self.assertEqual(s["probability_weighted_final"], 119916.74)

    def test_missing_assumptions_unavailable_not_normalized(self):
        s = run_scenario({"base_value": 100, "periods": 2, "assumptions": {
            "base": {"growth_pct_per_period": 10, "probability": 0.9},
            "bull": {"growth_pct_per_period": 20, "probability": 0.9},
            "bear": {"growth_pct_per_period": 0, "probability": 0.9}}})
        self.assertTrue(s["available"])
        self.assertIsNone(s["probability_weighted_final"])
        self.assertIn("sum to 2.7", s["probability_weighted_reason"])
        self.assertIsNone(s["cases"]["base"]["final_profit"])
        s = run_scenario({"base_value": 100, "periods": 2, "assumptions": {
            "base": {"growth_pct_per_period": 10}}})
        self.assertFalse(s["available"])
        self.assertIn("bull", s["reason"])


class TestBriefAndCli(unittest.TestCase):
    def test_brief_labels_synthetic_and_derives_actions(self):
        brief = build_brief(load_store(EXAMPLE), budget_usd=40000)
        md = render_markdown(brief)
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertIn("at_risk", md)
        self.assertTrue(any("Decide D1" in a
                            for a in brief["next_actions"]))
        empty_md = render_markdown(build_brief(empty_store()))
        self.assertIn("Unavailable: no OKRs supplied", empty_md)

    def test_cli_subcommands_and_exit_codes(self):
        for argv in (["okrs", str(EXAMPLE)], ["swot", str(EXAMPLE)],
                     ["decisions", str(EXAMPLE)],
                     ["portfolio", str(EXAMPLE), "--budget", "40000"],
                     ["scenarios", str(EXAMPLE)],
                     ["brief", str(EXAMPLE), "--format", "json"]):
            code, out, _ = run_cli(argv)
            self.assertEqual(code, 0, argv)
            json.loads(out)
        code, out, _ = run_cli(["brief", str(EXAMPLE)])
        self.assertEqual(code, 0)
        self.assertIn("# Executive brief", out)
        code, out, _ = run_cli(["scenario", "--base-value", "1000",
                                "--periods", "2", "--base-growth", "10",
                                "--bull-growth", "20",
                                "--bear-growth", "-5"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["cases"]["base"]["final_value"],
                         1210.0)
        code, _, err = run_cli(["okrs", "/nonexistent/store.json"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_cli_init_add_update_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            path = str(Path(t) / "store.json")
            self.assertEqual(run_cli(["init", path])[0], 0)
            self.assertEqual(run_cli(["init", path])[0], 2)  # no clobber
            code, out, _ = run_cli(["add-okr", path, "--json", json.dumps({
                "id": "O1", "title": "Goal",
                "key_results": [{"id": "K1", "current": 1,
                                 "target": 4}]})])
            self.assertEqual(code, 0)
            self.assertEqual(run_cli(["add-okr", path, "--json",
                                      '{"id": "O1"}'])[0], 2)  # dup id
            code, out, _ = run_cli(["update-kr", path, "--objective-id",
                                    "O1", "--kr-id", "K1",
                                    "--current", "3"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["okrs"]["objectives"][0]
                             ["progress_pct"], 75.0)
            code, _, _ = run_cli(["add-swot", path, "--quadrant",
                                  "strengths", "--text", "Team",
                                  "--impact", "4"])
            self.assertEqual(code, 0)
            self.assertEqual(load_store(path)["swot"]["strengths"][0]
                             ["impact"], 4.0)

    def test_demo_and_langchain_tools_plain_functions(self):
        code, out, _ = run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertIn("SYNTHETIC", demo["data_label"])
        self.assertEqual(demo["okrs"]["mean_progress_pct"], 37.83)
        from ceostrategy.langchain_tools import TOOLS, SYSTEM_PROMPT
        self.assertEqual(len(TOOLS), 5)
        self.assertIn("unavailable", SYSTEM_PROMPT)
        # Plain-function path (langchain_core absent) or tool objects:
        okr_tool = TOOLS[0]
        result = okr_tool.invoke({"path": str(EXAMPLE)}) \
            if hasattr(okr_tool, "invoke") else okr_tool(str(EXAMPLE))
        self.assertIn("at_risk", result)

    def test_store_validation(self):
        with tempfile.TemporaryDirectory() as t:
            bad = Path(t) / "bad.json"
            bad.write_text('{"okrs": {"not": "a list"}}')
            with self.assertRaises(StoreError):
                load_store(bad)
            bad.write_text("not json")
            with self.assertRaises(StoreError):
                load_store(bad)


if __name__ == "__main__":
    unittest.main()
