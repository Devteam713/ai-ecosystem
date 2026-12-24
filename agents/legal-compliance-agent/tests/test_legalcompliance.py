import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from legalcompliance.checklists import checklist_runs
from legalcompliance.cli import main
from legalcompliance.contracts import contract_register
from legalcompliance.documents import document_inventory, version_key
from legalcompliance.ingest import IngestError, load_register, parse_date
from legalcompliance.langchain_tools import TOOLS, SYSTEM_PROMPT, risk_scores
from legalcompliance.obligations import obligation_tracker
from legalcompliance.report import analyze, render_markdown
from legalcompliance.risks import band, risk_register

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 24)


def write(tmp, obj, name="r.json"):
    p = Path(tmp) / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj),
                 encoding="utf-8")
    return str(p)


def load(tmp, obj):
    return load_register(write(tmp, obj))


class TestIngest(unittest.TestCase):
    def test_synthetic_label_and_coverage(self):
        with tempfile.TemporaryDirectory() as t:
            reg = load(t, {"_synthetic": True, "as_of": "2026-12-24",
                           "contracts": []})
            self.assertTrue(reg.synthetic)
            cov = reg.coverage()
            self.assertEqual(cov["section_counts"]["contracts"], 0)
            self.assertIn("risks", cov["missing_sections"])
            self.assertIn("SYNTHETIC", cov["data_label"])

    def test_bad_inputs_are_clean_errors(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(IngestError):
                load_register(str(Path(t) / "missing.json"))
            with self.assertRaises(IngestError):
                load(t, "{not json")
            with self.assertRaises(IngestError):
                load(t, [1, 2])
            reg = load(t, {"contracts": "nope", "bogus": 1})
            self.assertIsNone(reg.section("contracts"))
            self.assertTrue(reg.parse_errors)

    def test_parse_date(self):
        self.assertEqual(parse_date("2026-12-24"), AS_OF)
        self.assertIsNone(parse_date("24/12/2026"))
        self.assertIsNone(parse_date(None))


class TestContracts(unittest.TestCase):
    def test_alerts_expiry_notice_and_missing(self):
        with tempfile.TemporaryDirectory() as t:
            reg = load(t, {"contracts": [
                {"id": "C1", "title": "A", "parties": ["X", "Y"],
                 "start_date": "2026-02-01", "end_date": "2027-02-01",
                 "notice_days": 30, "status": "active", "value": 100},
                {"id": "C2", "title": "B", "parties": ["X"],
                 "start_date": "2024-01-01", "end_date": "2026-06-30"},
                {"id": "C3", "title": "C"},
                {"id": "C4", "title": "D", "parties": ["X"],
                 "end_date": "2027-01-15", "status": "terminated"}]})
            out = contract_register(reg, AS_OF, window_days=90)
            self.assertEqual(out["by_state"],
                             {"active": 1, "expired": 1,
                              "unknown_dates": 1, "terminated": 1})
            self.assertEqual(out["alert_count"], 1)
            alert = out["alerts"][0]
            self.assertEqual(alert["id"], "C1")
            self.assertEqual(alert["days_to_renewal_or_expiry"], 39)
            self.assertEqual(alert["notice_deadline"], "2027-01-02")
            self.assertIn("renewal_or_expiry_within_window", alert["alerts"])
            self.assertIn("notice_deadline_within_window", alert["alerts"])
            self.assertEqual(out["missing_dates_count"], 1)
            self.assertEqual(out["total_value"]["value"], 100.0)

    def test_missing_section_and_value_unavailable(self):
        with tempfile.TemporaryDirectory() as t:
            out = contract_register(load(t, {}), AS_OF)
            self.assertFalse(out["available"])
            self.assertIsNone(out["value"])
            reg = load(t, {"contracts": [{"id": "C1", "title": "A"}]})
            self.assertFalse(contract_register(reg, AS_OF)
                             ["total_value"]["available"])


class TestObligations(unittest.TestCase):
    def test_states_and_owners(self):
        with tempfile.TemporaryDirectory() as t:
            reg = load(t, {"obligations": [
                {"id": "O1", "title": "a", "owner": "A",
                 "due_date": "2026-12-01", "status": "open"},
                {"id": "O2", "title": "b", "owner": "B",
                 "due_date": "2027-01-10", "status": "open"},
                {"id": "O3", "title": "c", "owner": "A",
                 "due_date": "2027-06-01", "status": "open"},
                {"id": "O4", "title": "d", "owner": "B",
                 "due_date": "2026-11-01", "status": "completed"},
                {"id": "O5", "title": "e", "status": "open"}]})
            out = obligation_tracker(reg, AS_OF, window_days=30)
            self.assertEqual(out["by_state"],
                             {"overdue": 1, "due_soon": 1, "upcoming": 1,
                              "completed": 1, "no_due_date": 1})
            self.assertEqual(out["overdue"][0]["days_until_due"], -23)
            self.assertEqual(out["open_by_owner"],
                             {"A": 2, "B": 1, "(no owner supplied)": 1})


class TestChecklists(unittest.TestCase):
    def test_completion_and_pass_rate(self):
        with tempfile.TemporaryDirectory() as t:
            reg = load(t, {"checklists": [
                {"id": "K1", "items": [
                    {"label": "a", "status": "pass"},
                    {"label": "b", "status": "pass"},
                    {"label": "c", "status": "fail"},
                    {"label": "d", "status": "na"}]},
                {"id": "K2", "items": [
                    {"label": "a", "status": "pass"},
                    {"label": "b", "status": "pending"},
                    {"label": "c", "status": "weird"}]},
                {"id": "K3", "items": []}]})
            out = checklist_runs(reg)
            k1, k2, k3 = out["checklists"]
            self.assertEqual(k1["completion_pct"], 100.0)
            self.assertEqual(k1["pass_rate_pct"]["value"], 66.67)
            self.assertEqual(k1["failed_items"], ["c"])
            self.assertEqual(k2["unknown_statuses"], ["weird"])
            self.assertEqual(k2["counts"]["pending"], 2)
            self.assertFalse(k3["pass_rate_pct"]["available"])
            # totals pass 3, fail 1 -> 75%
            self.assertEqual(out["overall_pass_rate_pct"]["value"], 75.0)
            self.assertEqual(out["runs_with_failures"], ["K1"])


class TestDocuments(unittest.TestCase):
    def test_versioning_latest_duplicates_missing(self):
        with tempfile.TemporaryDirectory() as t:
            reg = load(t, {"documents": [
                {"id": "D1", "title": "P", "version": "1.0", "location": "a"},
                {"id": "D1", "title": "P", "version": "2.0", "location": "b"},
                {"id": "D1", "title": "P", "version": "1.10", "location": "c"},
                {"id": "D2", "title": "Q", "version": "1"},
                {"id": "D3", "title": "R", "version": "1", "location": "d"},
                {"id": "D3", "title": "R", "version": "1", "location": "e"},
                {"id": "D3", "title": "R", "location": "f"}]})
            out = document_inventory(reg)
            self.assertEqual(out["documents"], 3)
            self.assertEqual(out["rows_total"], 7)
            d1 = out["inventory"][0]
            self.assertEqual(d1["latest_version"], "2.0")  # 2.0 > 1.10
            self.assertEqual(d1["superseded_count"], 2)
            self.assertEqual(out["missing_location_count"], 1)
            self.assertEqual(out["missing_version_count"], 1)
            self.assertEqual(out["duplicate_versions"],
                             [{"document": "D3", "duplicate_versions": ["1"]}])
            self.assertEqual(version_key("v2.1"), (2, 1))
            self.assertIsNone(version_key("final"))


class TestRisks(unittest.TestCase):
    def test_scoring_bands_and_unscored(self):
        with tempfile.TemporaryDirectory() as t:
            reg = load(t, {"risks": [
                {"id": "R1", "title": "a", "likelihood": 4, "impact": 5,
                 "mitigation": "m"},
                {"id": "R2", "title": "b", "likelihood": 3, "impact": 3,
                 "mitigation": "m"},
                {"id": "R3", "title": "c", "likelihood": 2, "impact": 2},
                {"id": "R4", "title": "d", "likelihood": 9, "impact": 3,
                 "mitigation": "m"},
                {"id": "R5", "title": "e", "impact": 3}]})
            out = risk_register(reg)
            self.assertEqual((out["scored"], out["unscored"]), (3, 2))
            self.assertEqual(out["by_band"],
                             {"critical": 1, "medium": 1, "low": 1})
            self.assertEqual(out["average_score"]["value"], 11.0)
            self.assertEqual(out["top_risks"][0]["id"], "R1")
            self.assertEqual(out["without_mitigation"], ["R3", "R5"])
            self.assertFalse(out["risks"][3]["score"]["available"])
            self.assertEqual([band(s) for s in (4, 5, 10, 17)],
                             ["low", "medium", "high", "critical"])


class TestReportCliTools(unittest.TestCase):
    def test_analyze_and_markdown_carry_disclaimer(self):
        reg = load_register(ROOT / "examples" / "synthetic_register.json")
        report = analyze(reg, AS_OF)
        self.assertTrue(report["synthetic"])
        self.assertIn("not legal advice", report["disclaimer"])
        md = render_markdown(report)
        self.assertIn("SYNTHETIC SAMPLE DATA", md)
        self.assertIn("not legal advice", md)
        self.assertIn("OVERDUE O1", md)

    def test_cli_demo_and_subcommands(self):
        for argv in (["demo"],):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(argv), 0)
            out = json.loads(buf.getvalue())
            self.assertTrue(out["demo"] and out["synthetic"])
            self.assertEqual(out["contracts"]["alert_count"], 1)
            self.assertEqual(out["obligations"]["by_state"]["overdue"], 1)
        path = str(ROOT / "examples" / "synthetic_register.json")
        for argv in (["analyze", path], ["contracts", path],
                     ["obligations", path], ["checklists", path],
                     ["documents", path], ["risks", path],
                     ["report", path, "--format", "json"]):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(argv), 0, argv)
            json.loads(buf.getvalue())
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["report", path]), 0)
        self.assertIn("# Legal & Compliance tracking report", buf.getvalue())

    def test_cli_errors_exit_2(self):
        for argv in (["analyze", "/nonexistent.json"],
                     ["contracts", str(ROOT / "examples" /
                                       "synthetic_register.json"),
                      "--as-of", "not-a-date"]):
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(argv), 2, argv)
            self.assertIn("error:", err.getvalue())

    def test_langchain_tools_plain_functions(self):
        self.assertEqual(len(TOOLS), 4)
        self.assertIn("not legal advice", SYSTEM_PROMPT)
        out = json.loads(risk_scores(
            str(ROOT / "examples" / "synthetic_register.json"))
            if callable(risk_scores) and not hasattr(risk_scores, "invoke")
            else risk_scores.invoke(
                {"path": str(ROOT / "examples" / "synthetic_register.json")}))
        self.assertEqual(out["average_score"]["value"], 11.0)


if __name__ == "__main__":
    unittest.main()
