import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from internalaudit.core import (action_tracking, evidence_inventory,
                                findings_register, load_audit,
                                plan_coverage, render_markdown,
                                testing_checklist as _testing_checklist, universe_summary)
from internalaudit.cli import main

EX = Path(__file__).resolve().parent.parent / "examples" / \
    "synthetic_audit.json"

class TestAudit(unittest.TestCase):
    def setUp(self):
        self.data = load_audit(EX)

    def test_synthetic_label(self):
        self.assertIn("SYNTHETIC", self.data["_label"])

    def test_universe_missing_fields(self):
        u = universe_summary(self.data)
        self.assertEqual(u["entity_count"], 4)
        self.assertEqual(u["missing_fields"]["E-004"],
                         ["owner", "risk_rating"])

    def test_plan_coverage(self):
        p = plan_coverage(self.data, as_of="2026-02-01")
        self.assertEqual(p["coverage_pct"], 50.0)  # E-001, E-003 of 4
        self.assertEqual(p["unplanned_entities"], ["E-002", "E-004"])
        self.assertEqual(p["overdue_plan_items"], ["P-002"])
        self.assertEqual(len(p["plan_items_for_unknown_entities"]), 1)

    def test_checklist_results(self):
        c = _testing_checklist(self.data)
        self.assertEqual(c["by_result"],
                         {"pass": 1, "fail": 1, "unavailable": 1})
        self.assertEqual(c["failed_tests"], ["T-002"])
        self.assertEqual(c["tests_without_evidence"], ["T-003"])

    def test_invalid_result_rejected(self):
        bad = dict(self.data, tests=[{"id": "T", "result": "probably"}])
        with self.assertRaises(ValueError):
            _testing_checklist(bad)

    def test_findings(self):
        f = findings_register(self.data, as_of="2026-02-01")
        self.assertEqual(f["by_severity"]["high"], 1)
        self.assertEqual(f["by_severity"]["unavailable"], 1)
        self.assertEqual(f["open_critical_high"], ["F-001"])
        self.assertEqual(f["repeat_findings"], ["F-001"])
        ages = {x["id"]: x["age_days"] for x in f["findings"]}
        self.assertEqual(ages["F-001"], 62)
        self.assertFalse(ages["F-003"]["available"])

    def test_actions_overdue(self):
        a = action_tracking(self.data, as_of="2026-02-01")
        self.assertEqual([x["id"] for x in a["overdue_actions"]], ["A-001"])
        self.assertEqual(a["overdue_actions"][0]["days_overdue"], 17)
        self.assertEqual(a["actions_without_due_date"], ["A-003"])

    def test_evidence_inventory(self):
        e = evidence_inventory(self.data)
        self.assertEqual(e["evidence_count"], 3)
        self.assertEqual(e["evidence_not_linked_to_a_test"], ["EV-003"])
        status = {x["id"]: x["hash_status"] for x in e["evidence"]}
        self.assertTrue(status["EV-001"]["available"])
        self.assertFalse(status["EV-002"]["available"])  # no hash
        self.assertEqual(status["EV-003"]["value"], "malformed sha256")

    def test_evidence_content_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.json"
            p.write_text(json.dumps({"evidence": [
                {"id": "EV", "reference": "x", "content": "secret stuff"}]}))
            with self.assertRaises(ValueError):
                load_audit(p)

    def test_report_no_assurance(self):
        md = render_markdown(self.data, as_of="2026-02-01")
        self.assertIn("SYNTHETIC", md)
        self.assertIn("Independence", md)
        self.assertIn("not an audit opinion, assurance, or certification",
                      md)

    def test_cli_demo_and_error(self):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["findings", "/nonexistent.json"]), 2)

if __name__ == "__main__":
    unittest.main()
