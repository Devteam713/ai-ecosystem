import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from riskmgmt.core import (appetite_check, band, controls_mapping, heatmap,
                           kri_status, load_register, register_summary,
                           render_markdown, review_cycles, score_risk)
from riskmgmt.cli import main

EX = Path(__file__).resolve().parent.parent / "examples" / \
    "synthetic_risk_register.json"

class TestRisk(unittest.TestCase):
    def setUp(self):
        self.reg = load_register(EX)

    def test_synthetic_label(self):
        self.assertIn("SYNTHETIC", self.reg["_label"])

    def test_scoring_and_bands(self):
        s = score_risk({"id": "X", "likelihood": 4, "impact": 5,
                        "residual_likelihood": 2, "residual_impact": 5})
        self.assertEqual(s["inherent"]["value"], 20)
        self.assertEqual(s["inherent"]["band"], "extreme")
        self.assertEqual(s["residual"]["value"], 10)
        self.assertEqual([band(v) for v in (1, 5, 10, 17)],
                         ["low", "medium", "high", "extreme"])

    def test_missing_residual_unavailable_not_inherent(self):
        s = score_risk({"id": "X", "likelihood": 3, "impact": 3})
        self.assertFalse(s["residual"]["available"])
        self.assertIsNone(s["residual"]["value"])

    def test_invalid_rating_rejected(self):
        with self.assertRaises(ValueError):
            score_risk({"id": "X", "likelihood": 6, "impact": 3})
        with self.assertRaises(ValueError):
            score_risk({"id": "X", "likelihood": 2.5, "impact": 3})

    def test_summary_counts(self):
        s = register_summary(self.reg)
        self.assertEqual(s["risk_count"], 5)
        self.assertEqual(s["risks_without_controls"], ["R-003"])
        self.assertEqual(s["inherent_bands"]["unavailable"], 1)

    def test_controls_mapping(self):
        c = controls_mapping(self.reg)
        self.assertEqual(c["unmapped_controls"], ["C-005"])
        self.assertEqual(c["unknown_control_refs"],
                         [{"risk_id": "R-004", "control_id": "C-999"}])
        eff = {x["id"]: x["effectiveness"] for x in c["controls"]}
        self.assertEqual(eff["C-001"], "partial")
        self.assertFalse(eff["C-002"]["available"])

    def test_kri_status_both_directions(self):
        k = {x["id"]: x["status"] for x in kri_status(self.reg)["kris"]}
        self.assertEqual(k["KRI-1"]["value"], "amber")   # 7 >= amber 4
        self.assertEqual(k["KRI-2"]["value"], "amber")   # 5 <= amber 8
        self.assertFalse(k["KRI-3"]["available"])        # no value

    def test_appetite_breach_and_unassessed(self):
        a = appetite_check(self.reg)
        # R-001 residual 10 > operational max 9; R-002 9 > financial 6
        self.assertEqual({b["id"] for b in a["breaches"]}, {"R-001", "R-002"})
        self.assertEqual(a["within_appetite"], ["R-004"])
        self.assertEqual({u["id"] for u in a["unassessed"]},
                         {"R-003", "R-005"})

    def test_heatmap(self):
        h = heatmap(self.reg)
        self.assertEqual(h["inherent"]["cells_likelihood_x_impact"]["4x5"], 1)
        self.assertEqual(h["inherent"]["excluded_missing_rating"], ["R-005"])
        self.assertEqual(sum(h["residual"]["cells_likelihood_x_impact"]
                             .values()), 3)

    def test_review_cycles_overdue_and_missing(self):
        r = review_cycles(self.reg, as_of="2026-02-01")
        self.assertIn("R-002", r["overdue"])       # 2025-10-01 + 90d
        self.assertIn("R-003", r["unavailable"])   # no last_review
        self.assertIn("R-005", r["unavailable"])

    def test_secret_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.json"
            p.write_text(json.dumps({"risks": [{"id": "X",
                                                "password": "hunter2"}]}))
            with self.assertRaises(ValueError):
                load_register(p)

    def test_markdown_labels_synthetic(self):
        md = render_markdown(self.reg, as_of="2026-02-01")
        self.assertIn("SYNTHETIC", md)
        self.assertIn("R-001", md)

    def test_cli_demo_and_error(self):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["summary", "/nonexistent.json"]), 2)

if __name__ == "__main__":
    unittest.main()
