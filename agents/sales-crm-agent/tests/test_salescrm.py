import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from salescrm.cli import main
from salescrm.core import (conversion, deal_velocity, followups, pipeline,
                           score_lead, stale_deals, weighted_forecast)
from salescrm.ingest import (IngestError, export_deals, load_activities,
                             load_dataset, normalize_stage)
from salescrm.report import analyze, render_markdown
from salescrm.store import (add_deal, import_into_store, load_store,
                            log_activity, set_stage)

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)

DEALS = """id,name,company,email,source,stage,value,created_date,last_activity_date,expected_close_date,close_date,next_follow_up_date,owner,employees,engagement_score
A,Ava,Acme,ava@example.com,referral,negotiation,40000,2026-11-24,2026-12-23,2027-01-15,,2026-12-24,Erik,200,80
B,Ben,Beta,ben@example.com,web,proposal,20000,2026-12-01,2026-12-01,2027-01-10,,2026-12-20,Erik,50,40
C,Cara,Core,,web,new,5000,2026-12-20,2026-12-20,,,,Erik,,
D,Dan,Delta,dan@example.com,referral,won,30000,2026-11-01,2026-12-01,,2026-12-01,,Erik,100,90
E,Eli,Elm,eli@example.com,ads,lost,10000,2026-11-01,2026-12-05,,2026-12-05,,Erik,10,20
"""


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return str(p)


class TestIngest(unittest.TestCase):
    def test_csv_synthetic_label_and_stage_synonyms(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "d.csv", "# SYNTHETIC SAMPLE\n" + DEALS))
            self.assertTrue(ds.synthetic)
            self.assertEqual(ds.row_count, 5)
            self.assertIn("activity_count", ds.coverage()["missing_fields"])
        self.assertEqual(normalize_stage("Closed Won"), "won")
        self.assertEqual(normalize_stage("quote_sent"), "proposal")
        self.assertIsNone(normalize_stage("banana"))

    def test_json_aliases_money_and_probability_percent(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "d.json", json.dumps({"deals": [
                {"Deal ID": "X1", "Deal Name": "Big", "Pipeline Stage":
                 "qualified", "Deal Value": "$12,000",
                 "Win Probability": 40, "Lead Source": "web"}]}))
            ds = load_dataset(path)
            d = ds.deals[0]
            self.assertEqual((d["id"], d["value"], d["probability"]),
                             ("X1", 12000.0, 0.4))

    def test_map_override_and_errors(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "d.csv", "ref,amt,phase\nX,42,proposal\n")
            ds = load_dataset(path, map_override="id=ref,value=amt,stage=phase")
            self.assertEqual(ds.deals[0]["value"], 42.0)
            with self.assertRaises(IngestError):
                load_dataset(path, map_override="value=nope")
            with self.assertRaises(IngestError):
                load_dataset(str(Path(t) / "missing.csv"))


class TestCore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ds = load_dataset(write(self.tmp.name, "d.csv", DEALS))

    def tearDown(self):
        self.tmp.cleanup()

    def test_pipeline_and_weighted_forecast(self):
        p = pipeline(self.ds.deals, AS_OF)
        self.assertEqual(p["open_deals"], 3)
        self.assertEqual(p["stages"]["negotiation"]["value"], 40000.0)
        fc = weighted_forecast(self.ds.deals)
        # 40000*.75 + 20000*.50 + 5000*.05 = 40250
        self.assertEqual(fc["weighted_forecast"], 40250.0)
        self.assertEqual(fc["unweighted_open_pipeline"], 65000.0)
        self.assertEqual(fc["weighted_by_expected_close_month"],
                         {"2027-01": 40000.0})
        self.assertEqual(fc["forecast_deals_missing_expected_close_date"], 1)

    def test_scoring_components_and_missing_inputs(self):
        a = score_lead(self.ds.deals[0], AS_OF)
        # value20 + employees12 + engagement20 + completeness15 + recency20
        self.assertEqual(a["score"], 87.0)
        self.assertEqual(a["grade"], "A")
        c = score_lead(self.ds.deals[2], AS_OF)
        self.assertIn("employees", c["missing_inputs"])
        self.assertIn("engagement_score/activity_count", c["missing_inputs"])
        self.assertEqual(c["components"]["employees"], 0)

    def test_velocity_and_unavailable_when_no_closed(self):
        v = deal_velocity(self.ds.deals)
        self.assertEqual(v["win_rate_pct"]["value"], 50.0)
        self.assertEqual(v["avg_sales_cycle_days"]["value"], 30.0)
        # 3 open-with-value * avg 21666.67 * .5 / 30 = 1083.33
        self.assertAlmostEqual(v["pipeline_velocity_per_day"]["value"],
                               1083.33, places=2)
        open_only = [d for d in self.ds.deals if d["stage"] == "new"]
        v2 = deal_velocity(open_only)
        self.assertFalse(v2["win_rate_pct"]["available"])
        self.assertFalse(v2["pipeline_velocity_per_day"]["available"])

    def test_followups_and_stale(self):
        f = followups(self.ds.deals, AS_OF)
        self.assertEqual([r["id"] for r in f["due_now"]], ["B", "A"])
        self.assertEqual(f["due_now"][0]["days_overdue"], 4)
        self.assertEqual(f["open_deals_without_follow_up_date"], 1)
        s = stale_deals(self.ds.deals, AS_OF, stale_days=14)
        self.assertEqual([r["id"] for r in s["stale"]], ["B"])
        self.assertTrue(any("no touch in 23 days" in r
                            for r in s["stale"][0]["reasons"]))

    def test_conversion_by_stage_and_source(self):
        c = conversion(self.ds.deals)
        reached = {r["stage"]: r["reached_at_least"] for r in c["by_stage"]}
        # eligible = 3 open + 1 won; lost excluded
        self.assertEqual(reached, {"new": 4, "contacted": 3, "qualified": 3,
                                   "proposal": 3, "negotiation": 2,
                                   "won": 1})
        self.assertEqual(c["lost_deals_excluded_from_stage_conversion"], 1)
        self.assertEqual(c["by_source"]["referral"]
                         ["win_rate_closed_pct"], 100.0)
        self.assertIsNone(c["by_source"]["web"]["win_rate_closed_pct"])

    def test_forecast_unavailable_without_values(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "x.csv", "id,stage\nX,new\n"))
            fc = weighted_forecast(ds.deals)
            self.assertFalse(fc["weighted_forecast"]["available"])
            self.assertIn("reason", fc["weighted_forecast"])


class TestStoreExportReport(unittest.TestCase):
    def test_store_import_add_stage_log(self):
        with tempfile.TemporaryDirectory() as t:
            store = str(Path(t) / "store.json")
            src = write(t, "d.csv", DEALS)
            r = import_into_store(store, src)
            self.assertEqual((r["added"], r["total_deals_in_store"]), (5, 5))
            r2 = import_into_store(store, src)  # merge by id, no duplicates
            self.assertEqual(r2["updated_existing_ids"], 5)
            self.assertEqual(r2["total_deals_in_store"], 5)
            add_deal(store, {"id": "F", "name": "Fay", "stage": "qualified",
                             "value": 7000})
            with self.assertRaises(IngestError):
                add_deal(store, {"id": "F"})
            moved = set_stage(store, "F", "proposal", on="2026-12-24")
            self.assertEqual((moved["from"], moved["to"]),
                             ("qualified", "proposal"))
            logged = log_activity(store, "F", "call", "Spoke",
                                  on="2026-12-24",
                                  next_follow_up="2026-12-30")
            self.assertEqual(logged["next_follow_up_date"], "2026-12-30")
            data = load_store(store)
            self.assertEqual(len(data["activities"]), 2)
            with self.assertRaises(IngestError):
                log_activity(store, "NOPE", "call")

    def test_export_roundtrip_csv_and_json(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "d.csv", DEALS))
            for name in ("out.csv", "out.json"):
                out = str(Path(t) / name)
                export_deals(ds.deals, out)
                again = load_dataset(out)
                self.assertEqual(again.row_count, 5)
                self.assertEqual(again.deals[0]["value"], 40000.0)
            with self.assertRaises(IngestError):
                export_deals(ds.deals, str(Path(t) / "out.txt"))

    def test_activities_and_markdown_report(self):
        with tempfile.TemporaryDirectory() as t:
            ds = load_dataset(write(t, "d.csv", "# SYNTHETIC\n" + DEALS))
            acts, synthetic = load_activities(write(
                t, "a.csv",
                "# SYNTHETIC\ndeal_id,date,type,note\n"
                "A,2026-12-23,call,Hi\nZZ,2026-12-01,note,Orphan\n"))
            self.assertTrue(synthetic)
            rep = analyze(ds, AS_OF, activities=acts)
            self.assertEqual(rep["activity_log"]
                             ["activities_for_unknown_deal_ids"], 1)
            md = render_markdown(rep)
            self.assertIn("SYNTHETIC", md)
            self.assertIn("Weighted forecast (estimate): 40,250.00", md)
            # No activity log supplied -> unavailable, not inferred
            rep2 = analyze(ds, AS_OF)
            self.assertFalse(rep2["activity_log"]["available"])


class TestCliAndTools(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_commands_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            path = write(t, "d.csv", DEALS)
            for cmd in ("analyze", "pipeline", "score", "forecast",
                        "followups", "stale", "conversion"):
                code, out, _ = self.run_cli(
                    [cmd, path, "--as-of", "2026-12-24"])
                self.assertEqual(code, 0, cmd)
                json.loads(out)
            code, out, _ = self.run_cli(
                ["report", path, "--as-of", "2026-12-24"])
            self.assertEqual(code, 0)
            self.assertIn("# Sales CRM report", out)
            store = str(Path(t) / "s.json")
            code, _, _ = self.run_cli(["import", path, "--store", store])
            self.assertEqual(code, 0)
            code, out, _ = self.run_cli(["list", "--store", store])
            self.assertEqual(json.loads(out)["count"], 5)
            code, _, err = self.run_cli(["analyze", str(Path(t) / "no.csv")])
            self.assertEqual(code, 2)
            self.assertIn("error:", err)

    def test_demo_on_synthetic_examples(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertTrue(d["demo"])
        self.assertIn("SYNTHETIC", d["data_label"])
        self.assertEqual(d["coverage"]["rows"], 24)
        self.assertEqual(d["coverage"]["parse_errors"], {})

    def test_langchain_tools_plain_functions(self):
        from salescrm.langchain_tools import (SYSTEM_PROMPT, TOOLS,
                                             analyze_pipeline,
                                             followup_list)
        self.assertEqual(len(TOOLS), 4)
        self.assertIn("unavailable", SYSTEM_PROMPT)
        path = str(ROOT / "examples" / "synthetic_deals.csv")
        # Works whether wrapped by @tool or plain: use .invoke if present
        fn = analyze_pipeline
        result = (fn.invoke({"path": path, "as_of": "2026-12-24"})
                  if hasattr(fn, "invoke") else fn(path, "2026-12-24"))
        self.assertIn("SYNTHETIC", result)
        fn2 = followup_list
        result2 = (fn2.invoke({"path": path, "as_of": "2026-12-24"})
                   if hasattr(fn2, "invoke") else fn2(path, "2026-12-24"))
        self.assertGreater(json.loads(result2)["due_count"], 0)


if __name__ == "__main__":
    unittest.main()
