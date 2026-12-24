import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from esg.core import (disclosure_checklist, emissions_inventory,
                      goals_progress, load_esg, render_markdown,
                      resource_tracking)
from esg.cli import main

EX = Path(__file__).resolve().parent.parent / "examples" / "synthetic_esg.json"

class TestEsg(unittest.TestCase):
    def setUp(self):
        self.data = load_esg(EX)

    def test_synthetic_label(self):
        self.assertIn("SYNTHETIC", self.data["_label"])
        self.assertIn("NOT real emission factors", self.data["_label"])

    def test_emissions_math(self):
        e = emissions_inventory(self.data)
        # 1000x2.5 + 50000x0.4 + 2000x2.5 = 2500+20000+5000
        self.assertEqual(e["total_kg_co2e_estimate"], 27500.0)
        self.assertEqual(e["total_t_co2e_estimate"], 27.5)
        self.assertEqual(e["by_scope_kg"]["scope_2"], 20000.0)
        self.assertTrue(e["estimate"])

    def test_missing_factor_excluded_not_invented(self):
        e = emissions_inventory(self.data)
        self.assertEqual([x["id"] for x in e["excluded"]], ["ACT-3"])
        self.assertIn("no built-in factor", e["excluded"][0]["reason"])

    def test_missing_citation_excluded(self):
        data = {"activity": [{"id": "A", "activity_amount": 10,
                              "factor": 1.0}]}
        e = emissions_inventory(data)
        self.assertEqual(e["included_count"], 0)
        self.assertFalse(e["total_kg_co2e_estimate"]["available"])

    def test_unit_mismatch_warned(self):
        e = emissions_inventory(self.data)
        row = {r["id"]: r for r in e["records"]}["ACT-4"]
        self.assertIn("unit_warning", row)

    def test_negative_rejected(self):
        data = {"activity": [{"id": "A", "activity_amount": -1,
                              "factor": 1.0, "factor_source": "x"}]}
        with self.assertRaises(ValueError):
            emissions_inventory(data)

    def test_resources(self):
        r = resource_tracking(self.data)
        totals = {(t["type"], t["unit"]): t["total"] for t in r["totals"]}
        self.assertEqual(totals[("energy", "kWh")], 62000.0)
        self.assertEqual(totals[("water", "m3")], 850.0)
        self.assertEqual([x["id"] for x in r["excluded_missing_fields"]],
                         ["RES-5"])

    def test_goals(self):
        g = {x["id"]: x["progress_pct"]
             for x in goals_progress(self.data)["goals"]}
        self.assertEqual(g["G-1"]["value"], 50.0)  # 100->85 of 100->70
        self.assertFalse(g["G-1"]["met"])
        self.assertFalse(g["G-2"]["available"])    # no current
        self.assertFalse(g["G-3"]["available"])    # target == baseline

    def test_disclosures(self):
        d = disclosure_checklist(self.data)
        self.assertEqual(d["done_count"], 1)
        self.assertEqual(d["topic_count"], 10)
        self.assertEqual(d["unknown_topics_supplied"], ["made_up_topic"])
        statuses = {t["topic"]: t["status"] for t in d["topics"]}
        self.assertEqual(statuses["governance"]["value"], "done")
        self.assertFalse(statuses["water"]["available"])
        self.assertIn("not compliance", d["note"])

    def test_secret_refused(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "e.json"
            p.write_text(json.dumps({"activity": [{"id": "A",
                                                   "api_key": "x"}]}))
            with self.assertRaises(ValueError):
                load_esg(p)

    def test_markdown_labels_estimate_and_synthetic(self):
        md = render_markdown(self.data)
        self.assertIn("SYNTHETIC", md)
        self.assertIn("estimate", md.lower())
        self.assertIn("27.5", md)

    def test_cli_demo_and_error(self):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["emissions", "/nonexistent.json"]), 2)

if __name__ == "__main__":
    unittest.main()
