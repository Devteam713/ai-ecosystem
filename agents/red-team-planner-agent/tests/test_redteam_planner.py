import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from redteam_planner.catalog import check_selections, list_catalog
from redteam_planner.cli import main
from redteam_planner.engagement import (EngagementError, evaluate_target,
                                        load_engagement, register)
from redteam_planner.gate import evaluate_gate
from redteam_planner.report import analyze, render_markdown
from redteam_planner.roe import check_roe, roe_template
from redteam_planner.timeline import check_timeline

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
AS_OF = date(2026, 12, 24)


def write(tmp, name, obj):
    p = Path(tmp) / name
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj),
                 encoding="utf-8")
    return str(p)


def ready():
    return load_engagement(EXAMPLES / "synthetic_engagement_ready.json")


class TestRegister(unittest.TestCase):
    def test_valid_target_authorized(self):
        row = evaluate_target(
            {"target": "a.example", "owner": "o",
             "authorization_basis": "own_asset",
             "authorization_ref": "T-1",
             "authorization_expiry": "2027-01-01",
             "scope_in": ["a.example"]}, AS_OF)
        self.assertTrue(row["authorized"])
        self.assertEqual(row["days_until_expiry"], 8)

    def test_expired_missing_and_unknown_basis_refused(self):
        base = {"target": "a.example", "owner": "o",
                "authorization_basis": "own_asset",
                "authorization_expiry": "2027-01-01"}
        expired = evaluate_target({**base, "authorization_expiry":
                                   "2026-01-01"}, AS_OF)
        self.assertFalse(expired["authorized"])
        self.assertIn("expired", expired["problems"][0])
        no_basis = evaluate_target({k: v for k, v in base.items()
                                    if k != "authorization_basis"}, AS_OF)
        self.assertFalse(no_basis["authorized"])
        unknown = evaluate_target({**base, "authorization_basis":
                                   "verbal_ok"}, AS_OF)
        self.assertFalse(unknown["authorized"])
        no_expiry = evaluate_target({k: v for k, v in base.items()
                                     if k != "authorization_expiry"}, AS_OF)
        self.assertFalse(no_expiry["authorized"])

    def test_scope_conflict_blocks(self):
        row = evaluate_target(
            {"target": "a.example", "owner": "o",
             "authorization_basis": "own_asset",
             "authorization_expiry": "2027-01-01",
             "scope_in": ["x.example"], "scope_out": ["X.example"]}, AS_OF)
        self.assertFalse(row["authorized"])

    def test_blocked_example_register(self):
        data = load_engagement(
            EXAMPLES / "synthetic_engagement_blocked.json")
        reg = register(data, AS_OF)
        self.assertEqual((reg["targets_total"], reg["authorized"],
                          reg["not_authorized"]), (3, 1, 2))
        self.assertFalse(reg["all_authorized"])


class TestRoe(unittest.TestCase):
    def test_template_has_standard_prohibitions(self):
        tpl = roe_template()
        self.assertIn("denial_of_service",
                      tpl["roe"]["prohibited_activities"])
        self.assertIn("tabletop_exercise",
                      tpl["allowed_activity_catalog"])

    def test_complete_roe_passes(self):
        self.assertTrue(check_roe(ready()["roe"])["complete"])

    def test_conflict_and_unknown_activity_block(self):
        roe = dict(ready()["roe"])
        roe["allowed_activities"] = ["tabletop_exercise",
                                     "denial_of_service", "made_up_thing"]
        result = check_roe(roe)
        self.assertFalse(result["complete"])
        joined = " ".join(result["problems"])
        self.assertIn("both allowed and prohibited", joined)
        self.assertIn("not in catalog", joined)

    def test_missing_roe_incomplete(self):
        self.assertFalse(check_roe(None)["complete"])
        self.assertFalse(check_roe({})["complete"])


class TestCatalogSelections(unittest.TestCase):
    def test_catalog_ids_names_tactics_only(self):
        cat = list_catalog()
        self.assertEqual(cat["catalog_size"], 20)
        for row in cat["techniques"]:
            self.assertEqual(set(row), {"technique_id", "name", "tactic"})
        cred = list_catalog("Credential Access")
        self.assertTrue(all("Credential Access" in r["tactic"]
                            for r in cred["techniques"]))

    def test_unknown_technique_unavailable_not_invented(self):
        result = check_selections(
            [{"technique_id": "T9999", "target": "a.example",
              "detection_objective": "x"}],
            {"a.example"}, {"a.example"})
        row = result["selections"][0]
        self.assertFalse(row["valid"])
        self.assertIsNone(row["name"])

    def test_selection_on_unauthorized_target_invalid(self):
        result = check_selections(
            [{"technique_id": "T1078", "target": "b.example",
              "detection_objective": "x"}],
            set(), {"b.example"})
        self.assertFalse(result["selections"][0]["valid"])


class TestGateTimelineReport(unittest.TestCase):
    def test_ready_example_approvable(self):
        gate = evaluate_gate(ready(), AS_OF)["gate"]
        self.assertTrue(gate["approvable"], gate["blockers"])
        self.assertEqual(gate["approver"], "Example Approver")

    def test_blocked_example_names_blockers(self):
        data = load_engagement(
            EXAMPLES / "synthetic_engagement_blocked.json")
        gate = evaluate_gate(data, AS_OF)["gate"]
        self.assertFalse(gate["approvable"])
        joined = "\n".join(gate["blockers"])
        for needle in ("no named approver", "expired",
                       "authorization_basis missing",
                       "stop_conditions empty", "T9999",
                       "outside authorized RoE windows"):
            self.assertIn(needle, joined)

    def test_approved_but_expired_needs_reapproval(self):
        data = ready()
        data["engagement"]["status"] = "approved"
        gate = evaluate_gate(data, date(2027, 7, 1))["gate"]
        self.assertFalse(gate["approvable"])
        self.assertTrue(gate["reapproval_required"])

    def test_timeline_outside_window_flagged(self):
        tl = check_timeline(
            [{"timestamp": "2027-03-01", "actor": "op", "kind": "planned",
              "event": "x"}],
            [{"start": "2027-01-05", "end": "2027-01-09"}])
        self.assertEqual(tl["planned_outside_windows"], 1)

    def test_markdown_report_labels_synthetic_and_boundary(self):
        md = render_markdown(analyze(ready(), AS_OF))
        self.assertIn("synthetic", md)
        self.assertIn("no execution capability", md)
        self.assertIn("Approvable: **YES**", md)

    def test_secret_shaped_value_refused_not_echoed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write(tmp, "eng.json", {
                "engagement": {"name": "x",
                               "notes": "api_key=FAKEFAKEFAKE123456"},
                "targets": []})
            data = load_engagement(path)
            self.assertEqual(data["_secret_shaped_refused"], 1)
            self.assertNotIn("FAKEFAKEFAKE123456",
                             json.dumps(analyze(data, AS_OF)))

    def test_missing_file_clean_error(self):
        with self.assertRaises(EngagementError):
            load_engagement("/nonexistent/engagement.json")


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_demo(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        demo = json.loads(out)
        self.assertFalse(demo["blocked_example_gate"]["approvable"])
        self.assertTrue(demo["ready_example_gate"]["approvable"])

    def test_approve_refused_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = str(Path(tmp) / "approved.json")
            code, out, err = self.run_cli(
                ["approve",
                 str(EXAMPLES / "synthetic_engagement_blocked.json"),
                 "--approver", "Someone", "--out", out_path,
                 "--as-of", "2026-12-24"])
            self.assertEqual(code, 2)
            self.assertFalse(json.loads(out)["approved"])
            self.assertFalse(Path(out_path).exists())

    def test_approve_ready_writes_approved_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = str(Path(tmp) / "approved.json")
            code, out, _ = self.run_cli(
                ["approve",
                 str(EXAMPLES / "synthetic_engagement_ready.json"),
                 "--approver", "Example Approver", "--out", out_path,
                 "--as-of", "2026-12-24"])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(out)["approved"])
            written = json.loads(Path(out_path).read_text())
            self.assertEqual(written["engagement"]["status"], "approved")
            self.assertEqual(written["engagement"]["approver"],
                             "Example Approver")


if __name__ == "__main__":
    unittest.main()
